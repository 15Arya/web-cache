package cache

import (
	"math/rand/v2"
	"sync"
	"testing"
)

func all(capacity int) []Cache {
	return []Cache{
		NewLRU(capacity),
		NewSharded(capacity, 16, func(c int) Cache { return NewLRU(c) }),
		NewSharded(capacity, 16, func(c int) Cache { return NewSieve(c, ModeSIEVEAD, 6) }),
		NewSieve(capacity, ModeSIEVE, 0),
		NewSieve(capacity, ModeSIEVEG, 0),
		NewSieve(capacity, ModeSIEVEAD, 0),
		NewSieve(capacity, ModeSIEVEAD, 6),
	}
}

func size(c Cache) int {
	switch c := c.(type) {
	case *LRU:
		return c.l.n
	case *Sieve:
		return c.l.n
	case *Sharded:
		t := 0
		for _, p := range c.parts {
			t += size(p)
		}
		return t
	}
	return -1
}

func TestBasic(t *testing.T) {
	for _, c := range all(64) {
		for k := uint64(0); k < 1000; k++ {
			if _, ok := c.Get(k); !ok {
				c.Set(k, k*10)
			}
			if v, ok := c.Get(k); !ok || v != k*10 {
				t.Fatalf("%s: key %d not readable right after Set", c.Name(), k)
			}
			if size(c) > 64 {
				t.Fatalf("%s: holds %d objects, capacity 64", c.Name(), size(c))
			}
		}
	}
}

// The classic SIEVE example: a visited object survives, an unvisited one
// is evicted, and the hand does not reset.
func TestSieveKeepsVisited(t *testing.T) {
	c := NewSieve(3, ModeSIEVE, 0)
	for _, k := range []uint64{1, 2, 3} {
		c.Set(k, k)
	}
	c.Get(1) // 1 visited
	c.Set(4, 4)
	if _, ok := c.Get(1); !ok {
		t.Fatal("visited key 1 was evicted")
	}
	if _, ok := c.Get(2); ok {
		t.Fatal("key 2 should have been evicted (oldest unvisited)")
	}
}

func TestGhostReentry(t *testing.T) {
	c := NewSieve(2, ModeSIEVEG, 0)
	c.Set(1, 1)
	c.Set(2, 2)
	c.Set(3, 3) // evicts 1 into the ghost
	c.Set(1, 1) // ghost hit: 1 re-enters with visited set; evicts 2
	if c.idx.get(1).visited.Load() != 1 {
		t.Fatal("ghost hit should insert with visited bit set")
	}
}

// slotTable against a Go map, with heavy deletion (exercises backward shift).
func TestSlotTable(t *testing.T) {
	tab := newSlotTable(1000)
	ref := map[uint64]int32{}
	r := rand.New(rand.NewPCG(7, 7))
	for i := 0; i < 200000; i++ {
		k := r.Uint64N(3000)
		if _, ok := ref[k]; ok {
			tab.del(k)
			delete(ref, k)
		} else if len(ref) < 1000 {
			tab.put(k, int32(i))
			ref[k] = int32(i)
		}
		if tab.n != len(ref) {
			t.Fatalf("size %d, want %d", tab.n, len(ref))
		}
	}
	for k := uint64(0); k < 3000; k++ {
		want, ok := ref[k]
		if !ok {
			want = -1
		}
		if got := tab.get(k); got != want {
			t.Fatalf("key %d: got %d want %d", k, got, want)
		}
	}
}

// Run with -race: many goroutines hammering one small cache.
func TestConcurrent(t *testing.T) {
	for _, c := range all(500) {
		var wg sync.WaitGroup
		for g := 0; g < 8; g++ {
			wg.Add(1)
			go func(seed uint64) {
				defer wg.Done()
				r := rand.New(rand.NewPCG(seed, 1))
				for i := 0; i < 20000; i++ {
					k := r.Uint64N(2000)
					if v, ok := c.Get(k); ok {
						if v != k+7 {
							t.Errorf("%s: wrong value for %d", c.Name(), k)
							return
						}
					} else {
						c.Set(k, k+7)
					}
				}
			}(uint64(g))
		}
		wg.Wait()
		if s := size(c); s > 500 {
			t.Fatalf("%s: holds %d objects, capacity 500", c.Name(), s)
		}
	}
}
