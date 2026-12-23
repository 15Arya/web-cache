// lockprobe replays a trace single-threaded through 16 shards of SIEVE /
// SIEVE-AD (as the demo proxy builds them) and reports how long each insert
// holds its shard's lock: the hand's scan length and the wall time of Set.
// It was written to explain p99 spikes seen with SIEVE-AD in the proxy demo.
//
//	lockprobe -keys wiki_w.keys -cap 40000 -warm 2000000 -n 1000000
package main

import (
	"flag"
	"fmt"
	"log"
	"slices"
	"time"

	"sievecache/cache"
	"sievecache/internal/keys"
)

const shards = 16

func main() {
	path := flag.String("keys", "", ".keys file from extract")
	capacity := flag.Int("cap", 40000, "total capacity (objects), split over 16 shards")
	warm := flag.Int("warm", 2000000, "unmeasured warm-up requests")
	n := flag.Int("n", 1000000, "measured requests")
	flag.Parse()
	ks, err := keys.Load(*path)
	if err != nil {
		log.Fatal(err)
	}
	if len(ks) > *warm+*n {
		ks = ks[:*warm+*n]
	}
	type cfg struct {
		name  string
		mode  cache.Mode
		ghost float64
	}
	for _, c := range []cfg{{"SIEVE", cache.ModeSIEVE, 1}, {"SIEVE-AD g0.5", cache.ModeSIEVEAD, 0.5},
		{"SIEVE-AD g1.0", cache.ModeSIEVEAD, 1}} {
		parts := make([]*cache.Sieve, shards)
		for i := range parts {
			parts[i] = cache.NewSieveGhost(*capacity/shards, c.mode, 6, c.ghost)
		}
		var scans []int
		var durs []time.Duration
		miss := 0
		for i, k := range ks {
			p := parts[(k*0x9e3779b97f4a7c15)>>60]
			if _, ok := p.Get(k); ok {
				continue
			}
			t0 := time.Now()
			p.Set(k, k)
			d := time.Since(t0)
			if i >= *warm {
				miss++
				scans = append(scans, p.LastScan())
				durs = append(durs, d)
			}
		}
		slices.Sort(scans)
		slices.Sort(durs)
		q := func(f float64) int { return int(f * float64(len(scans)-1)) }
		long := 0
		for _, s := range scans {
			if s > *capacity/shards/2 {
				long++
			}
		}
		fmt.Printf("%-14s misses %d | scan nodes p50 %d p99 %d p99.9 %d max %d, scans > half a shard: %d"+
			" | Set time p50 %v p99 %v p99.9 %v max %v\n",
			c.name, miss, scans[q(.5)], scans[q(.99)], scans[q(.999)], scans[len(scans)-1], long,
			durs[q(.5)], durs[q(.99)], durs[q(.999)], durs[len(durs)-1])
	}
}
