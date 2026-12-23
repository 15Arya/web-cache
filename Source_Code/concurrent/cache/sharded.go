package cache

import "fmt"

// Sharded is the usual way to make a cache scale: split it into n independent
// caches (each with capacity/n) and route keys by hash, so threads mostly take
// different locks. The price is that it is no longer one cache: a hot shard
// evicts while others still have room, so the miss ratio can differ a little.
type Sharded struct {
	parts []Cache
	name  string
}

// NewSharded builds n parts with mk(capacity/n).
func NewSharded(capacity, n int, mk func(capacity int) Cache) *Sharded {
	s := &Sharded{parts: make([]Cache, n)}
	for i := range s.parts {
		s.parts[i] = mk(capacity / n)
	}
	s.name = fmt.Sprintf("%s-sh%d", s.parts[0].Name(), n)
	return s
}

func (s *Sharded) part(key uint64) Cache {
	// use different hash bits from the index's bucket choice
	return s.parts[(mix(key)>>40)%uint64(len(s.parts))]
}

// EvictNotifier is implemented by caches that can report evictions.
type EvictNotifier interface {
	SetOnEvict(f func(key uint64))
}

// SetOnEvict registers f on every part that supports it. Parts have separate
// locks, so f may be called concurrently from different shards.
func (s *Sharded) SetOnEvict(f func(key uint64)) {
	for _, p := range s.parts {
		if e, ok := p.(EvictNotifier); ok {
			e.SetOnEvict(f)
		}
	}
}

func (s *Sharded) Name() string                  { return s.name }
func (s *Sharded) Get(key uint64) (uint64, bool) { return s.part(key).Get(key) }
func (s *Sharded) Set(key, val uint64)           { s.part(key).Set(key, val) }
