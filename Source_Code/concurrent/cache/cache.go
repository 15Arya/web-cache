// Package cache implements thread-safe in-memory caches with LRU, SIEVE and
// SIEVE-AD eviction, so their throughput can be compared under many threads.
//
// All caches use the same key index (index: a hash table whose lookups take no
// lock) and differ only in eviction. Capacity is counted in objects, as in our
// simulations.
//
// The difference that matters for scaling is what a *hit* has to do:
//
//	LRU      move the object to the head of a shared list -> global lock
//	SIEVE    set the object's visited bit                -> no lock at all
//	SIEVE-AD same as SIEVE (plus a sampled request count)
//
// Misses (insert + evict) take the cache's global lock in every design.
package cache

import (
	"sync/atomic"
)

// Cache is a key -> value cache. Values are immutable once inserted.
type Cache interface {
	// Get returns the value for key and whether it was a hit.
	Get(key uint64) (uint64, bool)
	// Set inserts key (after a miss), evicting if the cache is full.
	// If another goroutine inserted key in the meantime, Set does nothing.
	Set(key, val uint64)
	Name() string
}

// node is one cached object. visited and everHit are written on the lock-free
// hit path, and hashNext is read by lock-free lookups, so those are atomics;
// everything else is guarded by the owning cache's global lock.
type node struct {
	key, val   uint64
	prev, next *node
	hashNext   atomic.Pointer[node]
	visited    atomic.Uint32
	everHit    atomic.Uint32
	inList     bool
}

// index is a chained hash table with a fixed number of buckets (a power of
// two, at least 2x the capacity).
//
// Readers (get) never lock: they follow atomic pointers. Writers (put, del)
// must be serialised by the caller -- every cache only changes its index
// while holding its global lock, so there is exactly one writer at a time.
// That makes lock-free reading safe: an insert publishes a fully built node
// with one atomic store, and a delete unlinks a node with one atomic store
// while leaving the removed node's own next pointer intact, so a reader that
// is standing on it can still walk on. Removed nodes are never reused (the
// garbage collector frees them once no reader holds them).
type index struct {
	buckets []atomic.Pointer[node]
	mask    uint64
}

func newIndex(capacity int) *index {
	n := 1
	for n < 2*capacity {
		n <<= 1
	}
	return &index{buckets: make([]atomic.Pointer[node], n), mask: uint64(n - 1)}
}

// mix spreads keys over buckets (trace IDs are not uniformly distributed).
func mix(k uint64) uint64 {
	k ^= k >> 33
	k *= 0xff51afd7ed558ccd
	k ^= k >> 33
	return k
}

func (ix *index) get(key uint64) *node {
	for n := ix.buckets[mix(key)&ix.mask].Load(); n != nil; n = n.hashNext.Load() {
		if n.key == key {
			return n
		}
	}
	return nil
}

// put requires the caller's write lock and that key is not present.
func (ix *index) put(n *node) {
	b := &ix.buckets[mix(n.key)&ix.mask]
	n.hashNext.Store(b.Load())
	b.Store(n)
}

// del requires the caller's write lock.
func (ix *index) del(n *node) {
	b := &ix.buckets[mix(n.key)&ix.mask]
	p := b.Load()
	if p == n {
		b.Store(n.hashNext.Load())
		return
	}
	for ; p != nil; p = p.hashNext.Load() {
		if p.hashNext.Load() == n {
			p.hashNext.Store(n.hashNext.Load())
			return
		}
	}
}

// list is an intrusive doubly linked list; head = most recently inserted.
// Callers hold the owning cache's global lock.
type list struct {
	head, tail *node
	n          int
}

func (l *list) pushHead(x *node) {
	x.prev = nil
	x.next = l.head
	if l.head != nil {
		l.head.prev = x
	}
	l.head = x
	if l.tail == nil {
		l.tail = x
	}
	l.n++
}

func (l *list) remove(x *node) {
	if x.prev != nil {
		x.prev.next = x.next
	} else {
		l.head = x.next
	}
	if x.next != nil {
		x.next.prev = x.prev
	} else {
		l.tail = x.prev
	}
	x.prev, x.next = nil, nil
	l.n--
}
