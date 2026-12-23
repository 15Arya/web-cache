// window computes single-threaded miss ratios over the same trace window the
// demo replays (warm-up, then measured part), for the same cache
// configurations, without HTTP. It shows what the demo should see before
// concurrency and request coalescing, and checks the window is representative.
//
//	window -keys cluster50.keys -start 5600000 -warm 2000000 -n 1000000 -cap 13274
package main

import (
	"flag"
	"fmt"
	"log"

	"sievecache/cache"
	"sievecache/internal/keys"
)

func main() {
	path := flag.String("keys", "", ".keys file")
	start := flag.Int("start", 0, "first request")
	warm := flag.Int("warm", 2_000_000, "warm-up requests")
	n := flag.Int("n", 1_000_000, "measured requests")
	capacity := flag.Int("cap", 10000, "cache capacity (objects)")
	flag.Parse()
	ks, err := keys.Load(*path)
	if err != nil {
		log.Fatal(err)
	}
	end := min(*start+*warm+*n, len(ks))
	sh := func(mk func(int) cache.Cache) cache.Cache { return cache.NewSharded(*capacity, 16, mk) }
	names := []string{"LRU-sh16", "SIEVE-sh16", "SIEVE-AD-sh16 g0.5", "SIEVE-AD-sh16 g1.0"}
	for ci, c := range []cache.Cache{
		sh(func(c int) cache.Cache { return cache.NewLRU(c) }),
		sh(func(c int) cache.Cache { return cache.NewSieve(c, cache.ModeSIEVE, 0) }),
		sh(func(c int) cache.Cache { return cache.NewSieveGhost(c, cache.ModeSIEVEAD, 0, 0.5) }),
		sh(func(c int) cache.Cache { return cache.NewSieveGhost(c, cache.ModeSIEVEAD, 0, 1.0) }),
	} {
		var miss, total int
		for i := *start; i < end; i++ {
			k := ks[i]
			_, ok := c.Get(k)
			if !ok {
				c.Set(k, k)
			}
			if i >= *start+*warm {
				total++
				if !ok {
					miss++
				}
			}
		}
		fmt.Printf("%-20s cap %d window miss ratio %.4f\n", names[ci], *capacity, float64(miss)/float64(total))
	}
}
