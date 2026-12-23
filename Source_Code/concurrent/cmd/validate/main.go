// validate replays a .keys trace single-threaded through the Go caches and
// prints miss ratios, to compare with libCacheSim at the same cache sizes.
//
//	validate -keys cluster53.keys -sizes 1000,10000,100000
package main

import (
	"flag"
	"fmt"
	"log"
	"strconv"
	"strings"

	"sievecache/cache"
	"sievecache/internal/keys"
)

func main() {
	path := flag.String("keys", "", ".keys file from extract")
	sizes := flag.String("sizes", "", "comma-separated cache sizes (objects)")
	flag.Parse()
	ks, err := keys.Load(*path)
	if err != nil {
		log.Fatal(err)
	}
	for _, s := range strings.Split(*sizes, ",") {
		capacity, err := strconv.Atoi(s)
		if err != nil {
			log.Fatal(err)
		}
		for _, c := range []cache.Cache{
			cache.NewLRU(capacity),
			cache.NewSieve(capacity, cache.ModeSIEVE, 0),
			cache.NewSieve(capacity, cache.ModeSIEVEG, 0),
			cache.NewSieve(capacity, cache.ModeSIEVEAD, 0),
		} {
			miss := 0
			for _, k := range ks {
				if _, ok := c.Get(k); !ok {
					miss++
					c.Set(k, k)
				}
			}
			fmt.Printf("%s size %d miss ratio %.4f\n", c.Name(), capacity, float64(miss)/float64(len(ks)))
		}
	}
}
