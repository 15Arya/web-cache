// bench measures throughput and latency of the caches with 1..N threads.
//
// Each worker goroutine runs a loop of "Get; on a miss, Set" over its own
// pre-generated key sequence (so key generation is not timed). Every 128th
// operation is timed individually for latency percentiles.
//
// Workloads:
//
//	zipf   synthetic Zipf(alpha) over -universe keys, a fresh sequence per worker
//	trace  a .keys file; worker i replays it starting at offset i/T of the trace
//
// Output: one CSV row per (algorithm, threads, repetition) on stdout.
package main

import (
	"flag"
	"fmt"
	"log"
	"math"
	"math/rand/v2"
	"os"
	"runtime/pprof"
	"slices"
	"strconv"
	"strings"
	"sync"
	"time"

	"sievecache/cache"
	"sievecache/internal/keys"
)

const sampleEvery = 128

func main() {
	workload := flag.String("workload", "zipf", "zipf or trace")
	keyFile := flag.String("keys", "", "trace .keys file (workload=trace)")
	label := flag.String("label", "", "workload label for the CSV (default: workload)")
	alpha := flag.Float64("alpha", 0.99, "Zipf skew")
	universe := flag.Int("universe", 1_000_000, "number of distinct keys (zipf)")
	capacity := flag.Int("cap", 100_000, "cache capacity (objects)")
	opsPer := flag.Int("ops", 4_000_000, "operations per thread")
	threadList := flag.String("threads", "1,2,4,8,16", "thread counts")
	algoList := flag.String("algos", "LRU,SIEVE,SIEVE-AD,LRU-sh16,SIEVE-sh16,SIEVE-AD-sh16",
		"caches; NAME-shN = NAME split into N shards")
	reps := flag.Int("reps", 3, "repetitions")
	header := flag.Bool("header", false, "print the CSV header")
	cpuProfile := flag.String("cpuprofile", "", "write a CPU profile here")
	flag.Parse()
	if *label == "" {
		*label = *workload
	}

	var threads []int
	for _, s := range strings.Split(*threadList, ",") {
		t, err := strconv.Atoi(s)
		if err != nil {
			log.Fatal(err)
		}
		threads = append(threads, t)
	}
	maxT := slices.Max(threads)

	if *cpuProfile != "" {
		f, err := os.Create(*cpuProfile)
		if err != nil {
			log.Fatal(err)
		}
		pprof.StartCPUProfile(f)
		defer pprof.StopCPUProfile()
	}

	// pre-generate one key sequence per worker, plus one more (the last) used
	// only to warm the cache up, so no worker replays its own warm-up keys
	seqs := make([][]uint64, maxT+1)
	switch *workload {
	case "zipf":
		cdf := zipfCDF(*universe, *alpha)
		for i := range seqs {
			r := rand.New(rand.NewPCG(uint64(i)+1, 42))
			seqs[i] = make([]uint64, *opsPer)
			for j := range seqs[i] {
				seqs[i][j] = uint64(sampleZipf(cdf, r)) * 0x9e3779b97f4a7c15 // scatter ids
			}
		}
	case "trace":
		ks, err := keys.Load(*keyFile)
		if err != nil {
			log.Fatal(err)
		}
		for i := range seqs {
			seqs[i] = make([]uint64, *opsPer)
			off := i * len(ks) / (maxT + 1)
			for j := range seqs[i] {
				seqs[i][j] = ks[(off+j)%len(ks)]
			}
		}
	default:
		log.Fatalf("unknown workload %q", *workload)
	}

	if *header {
		fmt.Println("workload,algo,threads,rep,cap,ops,seconds,mops,miss_ratio,p50_ns,p99_ns,p999_ns")
	}
	for _, algo := range strings.Split(*algoList, ",") {
		for _, t := range threads {
			for rep := 0; rep < *reps; rep++ {
				c := newCache(algo, *capacity)
				// warm up single-threaded on the spare sequence, untimed
				warm := seqs[maxT][:min(len(seqs[maxT]), 4**capacity)]
				for _, k := range warm {
					if _, ok := c.Get(k); !ok {
						c.Set(k, k)
					}
				}
				res := run(c, seqs[:t])
				fmt.Printf("%s,%s,%d,%d,%d,%d,%.4f,%.3f,%.4f,%d,%d,%d\n", *label, c.Name(), t, rep,
					*capacity, res.ops, res.secs, float64(res.ops)/res.secs/1e6, res.missRatio,
					res.p50, res.p99, res.p999)
				os.Stdout.Sync()
			}
		}
	}
}

// newCache builds a cache by name; "<name>-sh<N>" is <name> split into N shards.
func newCache(name string, capacity int) cache.Cache {
	if base, n, ok := strings.Cut(name, "-sh"); ok {
		parts, err := strconv.Atoi(n)
		if err != nil {
			log.Fatalf("bad shard count in %q", name)
		}
		return cache.NewSharded(capacity, parts, func(c int) cache.Cache { return newCache(base, c) })
	}
	switch name {
	case "LRU":
		return cache.NewLRU(capacity)
	case "SIEVE":
		return cache.NewSieve(capacity, cache.ModeSIEVE, 0)
	case "SIEVE-G":
		return cache.NewSieve(capacity, cache.ModeSIEVEG, 0)
	case "SIEVE-AD":
		return cache.NewSieve(capacity, cache.ModeSIEVEAD, 6)
	}
	log.Fatalf("unknown cache %q", name)
	return nil
}

type result struct {
	ops            int64
	secs           float64
	missRatio      float64
	p50, p99, p999 int64
}

func run(c cache.Cache, seqs [][]uint64) result {
	var wg sync.WaitGroup
	start := make(chan struct{})
	misses := make([]int64, len(seqs))
	lats := make([][]int64, len(seqs))
	for i, seq := range seqs {
		wg.Add(1)
		go func(i int, seq []uint64) {
			defer wg.Done()
			lat := make([]int64, 0, len(seq)/sampleEvery+1)
			var m int64
			<-start
			for j, k := range seq {
				if j%sampleEvery == 0 {
					t0 := time.Now()
					if _, ok := c.Get(k); !ok {
						m++
						c.Set(k, k)
					}
					lat = append(lat, int64(time.Since(t0)))
					continue
				}
				if _, ok := c.Get(k); !ok {
					m++
					c.Set(k, k)
				}
			}
			misses[i], lats[i] = m, lat
		}(i, seq)
	}
	t0 := time.Now()
	close(start)
	wg.Wait()
	secs := time.Since(t0).Seconds()

	var ops, miss int64
	var all []int64
	for i := range seqs {
		ops += int64(len(seqs[i]))
		miss += misses[i]
		all = append(all, lats[i]...)
	}
	slices.Sort(all)
	pct := func(p float64) int64 { return all[int(p*float64(len(all)-1))] }
	return result{ops, secs, float64(miss) / float64(ops), pct(0.5), pct(0.99), pct(0.999)}
}

func zipfCDF(n int, alpha float64) []float64 {
	cdf := make([]float64, n)
	sum := 0.0
	for i := 0; i < n; i++ {
		sum += 1 / math.Pow(float64(i+1), alpha)
		cdf[i] = sum
	}
	for i := range cdf {
		cdf[i] /= sum
	}
	return cdf
}

func sampleZipf(cdf []float64, r *rand.Rand) int {
	i, _ := slices.BinarySearch(cdf, r.Float64())
	return min(i, len(cdf)-1)
}
