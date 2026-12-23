package cache

import (
	"math/rand/v2"
	"sync"
	"sync/atomic"
)

// Mode selects the SIEVE variant, matching sieve-ad's mode= in libCacheSim
// (extension/libcachesim_patch/SieveAdaptive.c).
type Mode int

const (
	ModeSIEVE   Mode = 0 // plain SIEVE
	ModeSIEVEG  Mode = 1 // + ghost list: returning objects re-enter visited
	ModeSIEVEAD Mode = 2 // + adaptive protection of new objects
)

// Sieve is a thread-safe SIEVE / SIEVE-G / SIEVE-AD cache.
//
// Hit path: look the key up in the index and set its visited bit. No list is
// touched and no lock is taken. Only a miss takes the global lock, to run the
// hand and insert.
type Sieve struct {
	idx  *index
	mu   sync.Mutex // guards everything below except the request counters
	l    list
	hand *node
	cap  int
	mode Mode

	ghost *ghostFIFO

	// SIEVE-AD adaptation (same rule and thresholds as the C version)
	window      int64
	winStart    int64
	winGhostNew int64
	newObjFreq  uint32
	misses      int64
	checkEvery  int64
	sampleShift uint // count 1 in 2^sampleShift hits (0 = count every request)
	reqs        [64]paddedCounter

	onEvict func(key uint64) // optional, called with the lock held

	lastScan int // nodes the hand visited in the last eviction (diagnostics)
}

// LastScan returns how many nodes the hand visited in the most recent
// eviction, i.e. how long that eviction held the lock in list steps.
// Diagnostics only; read it from the goroutine that called Set.
func (c *Sieve) LastScan() int { return c.lastScan }

// SetOnEvict registers a function called (under the cache's lock) with the
// key of every evicted object, e.g. so a server can free the object's data.
func (c *Sieve) SetOnEvict(f func(key uint64)) { c.onEvict = f }

type paddedCounter struct {
	v atomic.Int64
	_ [56]byte
}

// NewSieve makes a cache of the given capacity (objects).
//
// sampleShift only matters for SIEVE-AD: the adaptive rule needs the number of
// requests per window, and counting every hit with an atomic add would put a
// contended write back on the hit path. With sampleShift=s each request adds
// 2^s with probability 2^-s instead. s=0 counts exactly (used to check the Go
// code against the simulator); the benchmarks use s=6.
func NewSieve(capacity int, mode Mode, sampleShift uint) *Sieve {
	return NewSieveGhost(capacity, mode, sampleShift, 1.0)
}

// NewSieveGhost is NewSieve with a ghost list of ghostRatio x capacity keys
// (ghost-ratio in the C version; the trade-off study recommends 0.5).
func NewSieveGhost(capacity int, mode Mode, sampleShift uint, ghostRatio float64) *Sieve {
	c := &Sieve{idx: newIndex(capacity), cap: capacity, mode: mode, sampleShift: sampleShift}
	if mode != ModeSIEVE {
		c.ghost = newGhostFIFO(int(float64(capacity) * ghostRatio))
	}
	c.window = int64(capacity) * 4
	if c.window < 1000 {
		c.window = 1000
	}
	c.checkEvery = 1
	if sampleShift > 0 {
		c.checkEvery = 64 // summing 64 counters on every miss is wasteful
	}
	return c
}

func (c *Sieve) Name() string {
	return [...]string{"SIEVE", "SIEVE-G", "SIEVE-AD"}[c.mode]
}

func (c *Sieve) countRequest(key uint64) {
	if c.sampleShift == 0 {
		c.reqs[mix(key)&63].v.Add(1)
	} else if rand.Uint64()&(1<<c.sampleShift-1) == 0 {
		c.reqs[mix(key)&63].v.Add(1 << c.sampleShift)
	}
}

func (c *Sieve) requestCount() int64 {
	var t int64
	for i := range c.reqs {
		t += c.reqs[i].v.Load()
	}
	return t
}

func (c *Sieve) Get(key uint64) (uint64, bool) {
	if c.mode == ModeSIEVEAD {
		c.countRequest(key)
	}
	n := c.idx.get(key)
	if n == nil {
		return 0, false
	}
	// Only write when the bit changes: popular objects stay visited, so most
	// hits are a pure read and the cache line is not bounced between cores.
	if n.visited.Load() == 0 {
		n.visited.Store(1)
	}
	if c.mode == ModeSIEVEAD && n.everHit.Load() == 0 {
		n.everHit.Store(1)
	}
	return n.val, true
}

// adapt closes every window that ended before the current request
// (see SieveAD_adapt in the C version for the reasoning).
func (c *Sieve) adapt() {
	c.misses++
	if c.misses%c.checkEvery != 0 {
		return
	}
	before := c.requestCount() - 1 // requests before the current one
	for before-c.winStart >= c.window {
		rate := float64(c.winGhostNew) / float64(c.window)
		if c.newObjFreq == 0 && rate > 0.10 {
			c.newObjFreq = 1
		} else if c.newObjFreq == 1 && rate < 0.05 {
			c.newObjFreq = 0
		}
		c.winStart += c.window
		c.winGhostNew = 0
	}
}

func (c *Sieve) Set(key, val uint64) {
	c.mu.Lock()
	defer c.mu.Unlock()
	if c.idx.get(key) != nil {
		return
	}
	if c.mode == ModeSIEVEAD {
		c.adapt()
	}

	freq := uint32(0)
	if c.ghost != nil {
		if found, everHit := c.ghost.remove(key); found {
			freq = 1 // it came back: it is reused, skip it once
			if !everHit {
				c.winGhostNew++
			}
		}
	}
	if c.mode == ModeSIEVEAD && c.newObjFreq == 1 {
		freq = 1
	}

	if c.l.n >= c.cap {
		c.evict()
	}
	n := &node{key: key, val: val, inList: true}
	n.visited.Store(freq)
	c.l.pushHead(n)
	c.idx.put(n)
}

// evict runs the SIEVE hand exactly as libCacheSim's Sieve_evict: from the
// hand (or the tail) towards the head, clearing visited bits, wrapping to the
// tail, and evicting the first unvisited object.
func (c *Sieve) evict() {
	o := c.hand
	if o == nil {
		o = c.l.tail
	}
	c.lastScan = 1
	for o.visited.Load() > 0 {
		c.lastScan++
		o.visited.Store(0)
		if o.prev == nil {
			o = c.l.tail
		} else {
			o = o.prev
		}
	}
	c.hand = o.prev
	c.l.remove(o)
	o.inList = false
	c.idx.del(o)
	if c.ghost != nil {
		c.ghost.add(o.key, o.everHit.Load() == 1)
	}
	if c.onEvict != nil {
		c.onEvict(o.key)
	}
}

// ghostFIFO remembers the keys of recently evicted objects (no values), in
// FIFO order, with removal from the middle on a ghost hit. Entries live in a
// fixed slab linked by int32 indices, so adding one allocates nothing and the
// garbage collector has no pointers to scan. Guarded by the owning cache's
// lock.
type ghostFIFO struct {
	m          slotTable
	slab       []gentry
	free       []int32
	head, tail int32 // -1 = none; head = newest
	cap        int
}

type gentry struct {
	key        uint64
	prev, next int32
	everHit    bool
}

func newGhostFIFO(capacity int) *ghostFIFO {
	if capacity < 1 {
		capacity = 1
	}
	g := &ghostFIFO{m: newSlotTable(capacity), slab: make([]gentry, capacity),
		free: make([]int32, capacity), head: -1, tail: -1, cap: capacity}
	for i := range g.free {
		g.free[i] = int32(capacity - 1 - i)
	}
	return g
}

func (g *ghostFIFO) unlink(i int32) {
	x := &g.slab[i]
	if x.prev >= 0 {
		g.slab[x.prev].next = x.next
	} else {
		g.head = x.next
	}
	if x.next >= 0 {
		g.slab[x.next].prev = x.prev
	} else {
		g.tail = x.prev
	}
	g.m.del(x.key)
	g.free = append(g.free, i)
}

func (g *ghostFIFO) add(key uint64, everHit bool) {
	for g.m.n >= g.cap {
		g.unlink(g.tail)
	}
	i := g.free[len(g.free)-1]
	g.free = g.free[:len(g.free)-1]
	g.slab[i] = gentry{key: key, prev: -1, next: g.head, everHit: everHit}
	if g.head >= 0 {
		g.slab[g.head].prev = i
	}
	g.head = i
	if g.tail < 0 {
		g.tail = i
	}
	g.m.put(key, i)
}

func (g *ghostFIFO) remove(key uint64) (found, everHit bool) {
	i := g.m.get(key)
	if i < 0 {
		return false, false
	}
	everHit = g.slab[i].everHit
	g.unlink(i)
	return true, everHit
}
