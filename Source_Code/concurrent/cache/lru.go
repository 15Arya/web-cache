package cache

import "sync"

// LRU: every hit moves the object to the head of one shared list, so every
// hit takes the global lock. This is the standard design (most LRU libraries
// guard the whole cache with one mutex).
type LRU struct {
	idx *index
	mu  sync.Mutex
	l   list
	cap int

	onEvict func(key uint64) // optional, called with the lock held
}

func NewLRU(capacity int) *LRU {
	return &LRU{idx: newIndex(capacity), cap: capacity}
}

// SetOnEvict registers a function called (under the cache's lock) with the
// key of every evicted object.
func (c *LRU) SetOnEvict(f func(key uint64)) { c.onEvict = f }

func (c *LRU) Name() string { return "LRU" }

func (c *LRU) Get(key uint64) (uint64, bool) {
	n := c.idx.get(key)
	if n == nil {
		return 0, false
	}
	c.mu.Lock()
	if n.inList { // it may have been evicted since the lookup
		c.l.remove(n)
		c.l.pushHead(n)
	}
	c.mu.Unlock()
	return n.val, true
}

func (c *LRU) Set(key, val uint64) {
	c.mu.Lock()
	defer c.mu.Unlock()
	if c.idx.get(key) != nil {
		return
	}
	if c.l.n >= c.cap {
		v := c.l.tail
		c.l.remove(v)
		v.inList = false
		c.idx.del(v)
		if c.onEvict != nil {
			c.onEvict(v.key)
		}
	}
	n := &node{key: key, val: val, inList: true}
	c.l.pushHead(n)
	c.idx.put(n)
}
