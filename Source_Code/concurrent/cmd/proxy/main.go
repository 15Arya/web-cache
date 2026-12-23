// proxy is an HTTP caching server built on the cache library: the "real
// application" for the end-to-end demo.
//
//	GET /obj/{key}?size=N   served from the cache, or fetched from the origin
//	GET /stats[?gc=1]       JSON counters; gc=1 runs the GC first so heap_bytes
//	                        is the live memory (cached bodies + metadata + ghost)
//
// The eviction policy (-algo) decides which keys are cached. Object bodies are
// kept in a sharded map next to the cache and freed through the cache's
// eviction callback. Concurrent misses on the same key are merged into one
// origin fetch ("request coalescing"), as production proxies do.
package main

import (
	"encoding/json"
	"flag"
	"fmt"
	"io"
	"log"
	"net/http"
	"runtime"
	"strconv"
	"strings"
	"sync"
	"sync/atomic"
	"time"

	"sievecache/cache"
)

func main() {
	addr := flag.String("addr", "127.0.0.1:9000", "listen address")
	origin := flag.String("origin", "http://127.0.0.1:9001", "origin base URL")
	algo := flag.String("algo", "SIEVE-sh16", "LRU, SIEVE, SIEVE-AD; -shN suffix = N shards")
	capacity := flag.Int("cap", 10000, "cache capacity (objects)")
	ghost := flag.Float64("ghost", 1.0, "SIEVE-AD ghost list size, x capacity")
	touchWaiters := flag.Bool("touch-waiters", false,
		"after a fetch that other requests waited on, count one hit on the new object")
	flag.Parse()

	c := newCache(*algo, *capacity, *ghost)
	var st store
	st.init()
	c.(cache.EvictNotifier).SetOnEvict(st.del)

	client := &http.Client{Transport: &http.Transport{
		MaxIdleConns: 1024, MaxIdleConnsPerHost: 1024, IdleConnTimeout: time.Minute}}
	var nReq, nHit, nMiss, nFetch, nFetchBytes, nCoalesced atomic.Int64
	var flight singleflight

	fetch := func(key uint64, size string) ([]byte, error) {
		resp, err := client.Get(fmt.Sprintf("%s/obj/%d?size=%s", *origin, key, size))
		if err != nil {
			return nil, err
		}
		defer resp.Body.Close()
		if resp.StatusCode != http.StatusOK {
			return nil, fmt.Errorf("origin: %s", resp.Status)
		}
		b, err := io.ReadAll(resp.Body)
		nFetch.Add(1)
		nFetchBytes.Add(int64(len(b)))
		return b, err
	}

	http.HandleFunc("/obj/", func(w http.ResponseWriter, req *http.Request) {
		key, err := strconv.ParseUint(strings.TrimPrefix(req.URL.Path, "/obj/"), 10, 64)
		if err != nil {
			http.Error(w, "bad key", http.StatusBadRequest)
			return
		}
		nReq.Add(1)
		if _, ok := c.Get(key); ok {
			if b, ok := st.get(key); ok {
				nHit.Add(1)
				w.Write(b)
				return
			}
		}
		nMiss.Add(1)
		b, err, leader, waited := flight.do(key, func() ([]byte, error) {
			b, err := fetch(key, req.URL.Query().Get("size"))
			if err == nil {
				st.put(key, b) // body first, so a hit always finds it
				c.Set(key, 0)
			}
			return b, err
		})
		if err != nil {
			http.Error(w, err.Error(), http.StatusBadGateway)
			return
		}
		if !leader {
			nCoalesced.Add(1)
		}
		// Requests that arrived while the object was being fetched would have
		// been hits if the fetch were instant. Tell the cache about (one of)
		// them, so SIEVE's visited bit sees the reuse.
		if *touchWaiters && waited {
			c.Get(key)
		}
		w.Write(b)
	})
	http.HandleFunc("/stats", func(w http.ResponseWriter, req *http.Request) {
		if req.URL.Query().Get("gc") == "1" {
			runtime.GC()
		}
		var ms runtime.MemStats
		runtime.ReadMemStats(&ms)
		json.NewEncoder(w).Encode(map[string]any{
			"algo": c.Name(), "cap": *capacity, "ghost": *ghost,
			"requests": nReq.Load(), "hits": nHit.Load(), "misses": nMiss.Load(),
			"origin_fetches": nFetch.Load(), "origin_bytes": nFetchBytes.Load(),
			"stored_objects": st.len(), "heap_bytes": ms.HeapAlloc,
			"coalesced": nCoalesced.Load(), "touch_waiters": *touchWaiters,
		})
	})
	log.Printf("proxy %s cap %d ghost %.2f on %s -> %s", c.Name(), *capacity, *ghost, *addr, *origin)
	log.Fatal(http.ListenAndServe(*addr, nil))
}

func newCache(name string, capacity int, ghost float64) cache.Cache {
	if base, n, ok := strings.Cut(name, "-sh"); ok {
		parts, err := strconv.Atoi(n)
		if err != nil {
			log.Fatalf("bad shard count in %q", name)
		}
		return cache.NewSharded(capacity, parts, func(c int) cache.Cache { return newCache(base, c, ghost) })
	}
	switch name {
	case "LRU":
		return cache.NewLRU(capacity)
	case "SIEVE":
		return cache.NewSieve(capacity, cache.ModeSIEVE, 0)
	case "SIEVE-AD":
		return cache.NewSieveGhost(capacity, cache.ModeSIEVEAD, 6, ghost)
	}
	log.Fatalf("unknown cache %q", name)
	return nil
}

// store holds object bodies, sharded to keep lock contention low.
type store struct {
	shards [64]struct {
		mu sync.RWMutex
		m  map[uint64][]byte
	}
}

func (s *store) init() {
	for i := range s.shards {
		s.shards[i].m = make(map[uint64][]byte)
	}
}

func (s *store) shard(key uint64) int { return int((key * 0x9e3779b97f4a7c15) >> 58) }

func (s *store) get(key uint64) ([]byte, bool) {
	sh := &s.shards[s.shard(key)]
	sh.mu.RLock()
	b, ok := sh.m[key]
	sh.mu.RUnlock()
	return b, ok
}

func (s *store) put(key uint64, b []byte) {
	sh := &s.shards[s.shard(key)]
	sh.mu.Lock()
	sh.m[key] = b
	sh.mu.Unlock()
}

func (s *store) del(key uint64) {
	sh := &s.shards[s.shard(key)]
	sh.mu.Lock()
	delete(sh.m, key)
	sh.mu.Unlock()
}

func (s *store) len() int {
	n := 0
	for i := range s.shards {
		s.shards[i].mu.RLock()
		n += len(s.shards[i].m)
		s.shards[i].mu.RUnlock()
	}
	return n
}

// singleflight merges concurrent fetches of the same key into one.
type singleflight struct {
	mu sync.Mutex
	m  map[uint64]*call
}

type call struct {
	wg      sync.WaitGroup
	val     []byte
	err     error
	waiters int // guarded by singleflight.mu
}

// do runs fn once per key at a time; callers that arrive while it runs wait
// for its result. The caller that ran fn (the leader) gets waited=true if any
// other request joined it.
func (g *singleflight) do(key uint64, fn func() ([]byte, error)) (val []byte, err error, leader, waited bool) {
	g.mu.Lock()
	if g.m == nil {
		g.m = make(map[uint64]*call)
	}
	if c, ok := g.m[key]; ok {
		c.waiters++
		g.mu.Unlock()
		c.wg.Wait()
		return c.val, c.err, false, false
	}
	c := &call{}
	c.wg.Add(1)
	g.m[key] = c
	g.mu.Unlock()
	c.val, c.err = fn()
	c.wg.Done()
	g.mu.Lock()
	delete(g.m, key)
	w := c.waiters
	g.mu.Unlock()
	return c.val, c.err, true, w > 0
}
