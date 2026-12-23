// Package lru is a drop-in replacement for groupcache's LRU cache
// (github.com/golang/groupcache/lru) that evicts with SIEVE-AD instead of LRU.
//
// It has the same types, fields and methods, so a program switches from LRU
// to SIEVE-AD by changing one import path:
//
//	import "github.com/golang/groupcache/lru"   // before
//	import "sievecache/dropin/lru"              // after
//
// Like the original, it is not safe for concurrent use; groupcache and most
// users already guard it with a mutex. (The sharded, lock-free-hit version is
// sievecache/cache.)
//
// Differences a caller can observe:
//   - Get and Add on an existing key mark it "visited" instead of moving it to
//     the front; that is the whole point of SIEVE.
//   - RemoveOldest removes the object SIEVE-AD would evict next, which is not
//     necessarily the least recently used one.
//   - It keeps a ghost list of recently evicted keys (no values), GhostRatio x
//     MaxEntries of them, 0.5 by default. With MaxEntries 0 (no limit) nothing
//     is evicted, so there is no ghost.
package lru

import "container/list"

// A Key may be any value that is comparable. See http://golang.org/ref/spec#Comparison_operators
type Key interface{}

// Cache is a SIEVE-AD cache. It is not safe for concurrent access.
type Cache struct {
	// MaxEntries is the maximum number of cache entries before
	// an item is evicted. Zero means no limit.
	MaxEntries int

	// OnEvicted optionally specifies a callback function to be
	// executed when an entry is purged from the cache.
	OnEvicted func(key Key, value interface{})

	// GhostRatio is the ghost list's size as a fraction of MaxEntries.
	// Zero means the default, 0.5. Set it before the first Add.
	GhostRatio float64

	ll    *list.List // head = newest; the hand moves from the tail towards the head
	cache map[interface{}]*list.Element
	hand  *list.Element

	ghost    *list.List // FIFO of evicted keys, front = newest
	ghostIdx map[interface{}]*list.Element

	// SIEVE-AD: protect new objects while too many of them come back soon
	// after being evicted without a hit (same rule as SieveAdaptive.c).
	requests, winStart, winGhostNew int64
	protectNew                      bool
}

type entry struct {
	key     Key
	value   interface{}
	visited bool
	everHit bool
}

type ghostEntry struct {
	key     Key
	everHit bool
}

// New creates a new Cache.
// If maxEntries is zero, the cache has no limit and it's assumed
// that eviction is done by the caller.
func New(maxEntries int) *Cache {
	return &Cache{
		MaxEntries: maxEntries,
		ll:         list.New(),
		cache:      make(map[interface{}]*list.Element),
	}
}

func (c *Cache) init() {
	if c.cache == nil {
		c.cache = make(map[interface{}]*list.Element)
		c.ll = list.New()
	}
}

func (c *Cache) ghostCap() int {
	r := c.GhostRatio
	if r == 0 {
		r = 0.5
	}
	return max(1, int(float64(c.MaxEntries)*r))
}

func (c *Cache) window() int64 { return max(1000, 4*int64(c.MaxEntries)) }

// Add adds a value to the cache.
func (c *Cache) Add(key Key, value interface{}) {
	c.init()
	if ee, ok := c.cache[key]; ok {
		e := ee.Value.(*entry)
		e.value = value
		e.visited, e.everHit = true, true
		return
	}
	c.adapt()
	visited := c.protectNew
	if c.ghostIdx != nil {
		if ge, ok := c.ghostIdx[key]; ok {
			visited = true // it came back: it is reused, skip it once
			if !ge.Value.(*ghostEntry).everHit {
				c.winGhostNew++
			}
			c.ghost.Remove(ge)
			delete(c.ghostIdx, key)
		}
	}
	if c.MaxEntries != 0 && c.ll.Len() >= c.MaxEntries {
		c.evict()
	}
	c.cache[key] = c.ll.PushFront(&entry{key: key, value: value, visited: visited})
}

// Get looks up a key's value from the cache.
func (c *Cache) Get(key Key) (value interface{}, ok bool) {
	c.requests++
	if c.cache == nil {
		return
	}
	if ele, hit := c.cache[key]; hit {
		e := ele.Value.(*entry)
		e.visited, e.everHit = true, true
		return e.value, true
	}
	return
}

// Remove removes the provided key from the cache.
func (c *Cache) Remove(key Key) {
	if c.cache == nil {
		return
	}
	if ele, hit := c.cache[key]; hit {
		c.removeElement(ele)
	}
}

// RemoveOldest removes the entry SIEVE-AD would evict next.
func (c *Cache) RemoveOldest() {
	if c.cache == nil || c.ll.Len() == 0 {
		return
	}
	c.evict()
}

// Len returns the number of items in the cache.
func (c *Cache) Len() int {
	if c.cache == nil {
		return 0
	}
	return c.ll.Len()
}

// Clear purges all stored items from the cache.
func (c *Cache) Clear() {
	if c.OnEvicted != nil {
		for _, ele := range c.cache {
			e := ele.Value.(*entry)
			c.OnEvicted(e.key, e.value)
		}
	}
	c.ll, c.cache, c.hand = nil, nil, nil
	c.ghost, c.ghostIdx = nil, nil
}

// evict runs the SIEVE hand: from the hand (or the tail) towards the head,
// clearing visited bits and wrapping around, and evicts the first unvisited
// entry. Its key goes to the ghost list.
func (c *Cache) evict() {
	o := c.hand
	if o == nil {
		o = c.ll.Back()
	}
	for o.Value.(*entry).visited {
		o.Value.(*entry).visited = false
		if o = o.Prev(); o == nil {
			o = c.ll.Back()
		}
	}
	e := o.Value.(*entry)
	c.hand = o // removeElement moves the hand on to o's newer neighbour
	c.removeElement(o)
	c.remember(e.key, e.everHit)
}

func (c *Cache) removeElement(ele *list.Element) {
	if c.hand == ele {
		c.hand = ele.Prev()
	}
	c.ll.Remove(ele)
	e := ele.Value.(*entry)
	delete(c.cache, e.key)
	if c.OnEvicted != nil {
		c.OnEvicted(e.key, e.value)
	}
}

func (c *Cache) remember(key Key, everHit bool) {
	if c.ghost == nil {
		c.ghost = list.New()
		c.ghostIdx = make(map[interface{}]*list.Element)
	}
	for c.ghost.Len() >= c.ghostCap() {
		old := c.ghost.Back()
		delete(c.ghostIdx, old.Value.(*ghostEntry).key)
		c.ghost.Remove(old)
	}
	c.ghostIdx[key] = c.ghost.PushFront(&ghostEntry{key: key, everHit: everHit})
}

// adapt closes every window of 4 x MaxEntries requests that ended before the
// current one. If more than 10% of a window's requests were ghost hits on
// objects that were never hit while cached, new objects are protected (enter
// as visited); protection is turned off again below 5%.
func (c *Cache) adapt() {
	w := c.window()
	before := c.requests - 1
	for before-c.winStart >= w {
		rate := float64(c.winGhostNew) / float64(w)
		if !c.protectNew && rate > 0.10 {
			c.protectNew = true
		} else if c.protectNew && rate < 0.05 {
			c.protectNew = false
		}
		c.winStart += w
		c.winGhostNew = 0
	}
}
