package lru

import (
	"os"
	"path/filepath"
	"testing"

	"sievecache/cache"
	"sievecache/internal/keys"
)

// TestGet, TestRemove and TestEvict follow groupcache's lru_test.go (Apache
// 2.0, Google), to show the API behaves the same; the rest are checks of
// the SIEVE-specific behaviour and an equivalence check against the
// libCacheSim-validated SIEVE-AD in sievecache/cache.

type simpleStruct struct {
	int
	string
}

type complexStruct struct {
	int
	simpleStruct
}

var getTests = []struct {
	name       string
	keyToAdd   interface{}
	keyToGet   interface{}
	expectedOk bool
}{
	{"string_hit", "myKey", "myKey", true},
	{"string_miss", "myKey", "nonsense", false},
	{"simple_struct_hit", simpleStruct{1, "two"}, simpleStruct{1, "two"}, true},
	{"simple_struct_miss", simpleStruct{1, "two"}, simpleStruct{0, "noway"}, false},
	{"complex_struct_hit", complexStruct{1, simpleStruct{2, "three"}},
		complexStruct{1, simpleStruct{2, "three"}}, true},
}

func TestGet(t *testing.T) {
	for _, tt := range getTests {
		lru := New(0)
		lru.Add(tt.keyToAdd, 1234)
		val, ok := lru.Get(tt.keyToGet)
		if ok != tt.expectedOk {
			t.Fatalf("%s: cache hit = %v; want %v", tt.name, ok, !ok)
		} else if ok && val != 1234 {
			t.Fatalf("%s expected get to return 1234 but got %v", tt.name, val)
		}
	}
}

func TestRemove(t *testing.T) {
	lru := New(0)
	lru.Add("myKey", 1234)
	if val, ok := lru.Get("myKey"); !ok {
		t.Fatal("TestRemove returned no match")
	} else if val != 1234 {
		t.Fatalf("TestRemove failed.  Expected %d, got %v", 1234, val)
	}

	lru.Remove("myKey")
	if _, ok := lru.Get("myKey"); ok {
		t.Fatal("TestRemove returned a removed entry")
	}
}

func TestEvict(t *testing.T) {
	evictedKeys := make([]Key, 0)
	onEvictedFun := func(key Key, value interface{}) {
		evictedKeys = append(evictedKeys, key)
	}

	lru := New(20)
	lru.OnEvicted = onEvictedFun
	for i := 0; i < 22; i++ {
		lru.Add(i, 1234)
	}

	if len(evictedKeys) != 2 {
		t.Fatalf("got %d evicted keys; want 2", len(evictedKeys))
	}
	if evictedKeys[0] != Key(0) {
		t.Fatalf("got %v in first evicted key; want %v", evictedKeys[0], 0)
	}
	if evictedKeys[1] != Key(1) {
		t.Fatalf("got %v in second evicted key; want %v", evictedKeys[1], 1)
	}
}

// SIEVE: a visited object survives one pass of the hand; LRU order does not
// matter.
func TestVisitedSurvives(t *testing.T) {
	var evicted []Key
	c := New(3)
	c.OnEvicted = func(k Key, _ interface{}) { evicted = append(evicted, k) }
	c.Add("a", 1)
	c.Add("b", 2)
	c.Add("c", 3)
	c.Get("a") // a is the oldest but visited
	c.Add("d", 4)
	if len(evicted) != 1 || evicted[0] != "b" {
		t.Fatalf("evicted %v; want [b]", evicted)
	}
	if _, ok := c.Get("a"); !ok {
		t.Fatal("visited object a was evicted")
	}
}

// A key that returns soon after eviction is found in the ghost list and
// enters as visited, so it survives the next eviction.
func TestGhostHit(t *testing.T) {
	c := New(2)
	c.Add("a", 1)
	c.Add("b", 2)
	c.Add("c", 3) // evicts a -> ghost
	c.Add("a", 1) // ghost hit: enters visited; evicts b
	c.Add("d", 4) // must evict c, not a
	if _, ok := c.Get("a"); !ok {
		t.Fatal("ghost-hit object a was evicted first")
	}
	if _, ok := c.Get("c"); ok {
		t.Fatal("c should have been evicted")
	}
}

func TestClearAndLen(t *testing.T) {
	n := 0
	c := New(10)
	c.OnEvicted = func(Key, interface{}) { n++ }
	for i := 0; i < 5; i++ {
		c.Add(i, i)
	}
	if c.Len() != 5 {
		t.Fatalf("Len = %d; want 5", c.Len())
	}
	c.Clear()
	if n != 5 || c.Len() != 0 {
		t.Fatalf("after Clear: %d callbacks, Len %d", n, c.Len())
	}
	c.Add(1, 1) // usable again after Clear
	if _, ok := c.Get(1); !ok {
		t.Fatal("cache unusable after Clear")
	}
}

func TestRemoveOldestAndRemoveHand(t *testing.T) {
	c := New(4)
	for i := 0; i < 6; i++ { // evictions place the hand inside the list
		c.Add(i, i)
	}
	c.Remove(c.hand.Value.(*entry).key) // removing the hand's entry must be safe
	for c.Len() > 0 {
		c.RemoveOldest()
	}
	c.Add(9, 9)
	if _, ok := c.Get(9); !ok {
		t.Fatal("cache unusable after emptying")
	}
}

// Same decisions as sievecache/cache's SIEVE-AD (exact request counting), whose
// miss ratios match libCacheSim, on a real trace. Skipped if the keys are not
// extracted (see prepare.sh).
func TestMatchesValidatedSieveAD(t *testing.T) {
	home, _ := os.UserHomeDir()
	path := filepath.Join(home, "sieve", "keys", "cluster53.keys")
	ks, err := keys.Load(path)
	if err != nil {
		t.Skip("no trace keys:", err)
	}
	ks = ks[:min(len(ks), 3_000_000)]
	for _, capacity := range []int{726, 7264} {
		for _, ratio := range []float64{0.5, 1.0} {
			ref := cache.NewSieveGhost(capacity, cache.ModeSIEVEAD, 0, ratio)
			c := New(capacity)
			c.GhostRatio = ratio
			var mRef, m int
			for _, k := range ks {
				if _, ok := ref.Get(k); !ok {
					mRef++
					ref.Set(k, 0)
				}
				if _, ok := c.Get(k); !ok {
					m++
					c.Add(k, nil)
				}
			}
			if m != mRef {
				t.Errorf("cap %d ghost %.1f: %d misses, reference %d", capacity, ratio, m, mRef)
			} else {
				t.Logf("cap %d ghost %.1f: miss ratio %.4f, same as reference", capacity, ratio,
					float64(m)/float64(len(ks)))
			}
		}
	}
}
