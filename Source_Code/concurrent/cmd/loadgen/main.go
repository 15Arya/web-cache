// loadgen replays a real trace through the caching proxy over HTTP, with many
// concurrent clients, and reports what an operator would look at.
//
// Requests [start, start+warm) warm the cache up as fast as possible (not
// measured); requests [start+warm, start+warm+n) are measured, at a fixed
// rate (-rate, open loop) or as fast as -clients allow (closed loop). All
// clients take the next request from one shared cursor, so the trace order is
// (almost) kept.
//
// Output: one CSV row on stdout (header with -header).
package main

import (
	"encoding/json"
	"flag"
	"fmt"
	"io"
	"log"
	"net/http"
	"slices"
	"sync"
	"sync/atomic"
	"time"

	"sievecache/internal/keys"
)

type stats struct {
	Algo          string  `json:"algo"`
	Cap           int     `json:"cap"`
	Ghost         float64 `json:"ghost"`
	Requests      int64   `json:"requests"`
	Hits          int64   `json:"hits"`
	Misses        int64   `json:"misses"`
	OriginFetches int64   `json:"origin_fetches"`
	OriginBytes   int64   `json:"origin_bytes"`
	StoredObjects int64   `json:"stored_objects"`
	HeapBytes     int64   `json:"heap_bytes"`
}

func main() {
	proxy := flag.String("proxy", "http://127.0.0.1:9000", "proxy base URL")
	keyFile := flag.String("keys", "", ".keys file")
	sizeFile := flag.String("sizes", "", ".sizes file")
	start := flag.Int("start", 0, "first request of the trace to use")
	warm := flag.Int("warm", 1_000_000, "warm-up requests (not measured)")
	n := flag.Int("n", 2_000_000, "measured requests")
	clients := flag.Int("clients", 64, "concurrent clients (warm-up, and closed-loop measurement)")
	rate := flag.Float64("rate", 0, "measured phase: requests/s, open loop (0 = closed loop)")
	openWorkers := flag.Int("workers", 512, "open loop: max requests in flight")
	label := flag.String("label", "", "scenario label for the CSV")
	header := flag.Bool("header", false, "print the CSV header")
	flag.Parse()
	if *header {
		fmt.Println("scenario,algo,ghost,cap,rate,n,seconds,rps,mean_us,p50_us,p99_us,p999_us," +
			"miss_ratio,origin_fetches,origin_mb,origin_fetch_ratio,heap_mb,stored_objects,errors")
		if *keyFile == "" {
			return
		}
	}

	ks, err := keys.Load(*keyFile)
	if err != nil {
		log.Fatal(err)
	}
	sz, err := keys.LoadSizes(*sizeFile)
	if err != nil {
		log.Fatal(err)
	}
	if len(sz) != len(ks) {
		log.Fatalf("keys (%d) and sizes (%d) differ in length", len(ks), len(sz))
	}
	end := min(*start+*warm+*n, len(ks))

	conns := 2 * max(*clients, *openWorkers)
	client := &http.Client{Transport: &http.Transport{
		MaxIdleConns: conns, MaxIdleConnsPerHost: conns}}

	var errs atomic.Int64
	// replay sends requests [from, to). rate=0: closed loop, each client sends
	// its next request as soon as the last one finishes. rate>0: open loop, a
	// pacer releases requests as they fall due (t0 + (i-from)/rate), whatever
	// the server does, and idle workers send them at once. The pacer releases
	// in small batches because sleeps on WSL overshoot by ~1 ms, so per-request
	// sleeps would add timer error to every latency. Latency is measured from
	// the moment a request is sent.
	replay := func(from, to, nClients int, rate float64, record bool) ([]int64, float64) {
		var cursor atomic.Int64
		cursor.Store(int64(from))
		var due chan int
		if rate > 0 {
			due = make(chan int, 1<<20)
		}
		next := func() int {
			if due == nil {
				return int(cursor.Add(1) - 1)
			}
			if i, ok := <-due; ok {
				return i
			}
			return to
		}
		lats := make([][]int64, nClients)
		var wg sync.WaitGroup
		t0 := time.Now()
		if due != nil {
			go func() {
				sent := from
				for sent < to {
					now := min(to, from+int(time.Since(t0).Seconds()*rate))
					for ; sent < now; sent++ {
						due <- sent
					}
					time.Sleep(200 * time.Microsecond)
				}
				close(due)
			}()
		}
		for c := 0; c < nClients; c++ {
			wg.Add(1)
			go func(c int) {
				defer wg.Done()
				var lat []int64
				buf := make([]byte, 64<<10)
				for {
					i := next()
					if i >= to {
						break
					}
					url := fmt.Sprintf("%s/obj/%d?size=%d", *proxy, ks[i], sz[i])
					t := time.Now()
					resp, err := client.Get(url)
					if err == nil {
						io.CopyBuffer(io.Discard, resp.Body, buf)
						resp.Body.Close()
						if resp.StatusCode != http.StatusOK {
							errs.Add(1)
						}
					} else {
						errs.Add(1)
					}
					if record {
						lat = append(lat, int64(time.Since(t)))
					}
				}
				lats[c] = lat
			}(c)
		}
		wg.Wait()
		secs := time.Since(t0).Seconds()
		var all []int64
		for _, l := range lats {
			all = append(all, l...)
		}
		return all, secs
	}

	replay(*start, *start+*warm, *clients, 0, false)
	before := getStats(*proxy, false)
	nc := *clients
	if *rate > 0 {
		nc = *openWorkers
	}
	lat, secs := replay(*start+*warm, end, nc, *rate, true)
	after := getStats(*proxy, true)

	slices.Sort(lat)
	pct := func(p float64) float64 { return float64(lat[int(p*float64(len(lat)-1))]) / 1e3 }
	var sum float64
	for _, v := range lat {
		sum += float64(v)
	}
	req := after.Requests - before.Requests
	fetches := after.OriginFetches - before.OriginFetches
	fmt.Printf("%s,%s,%.2f,%d,%.0f,%d,%.2f,%.0f,%.1f,%.1f,%.1f,%.1f,%.4f,%d,%.1f,%.4f,%.1f,%d,%d\n",
		*label, after.Algo, after.Ghost, after.Cap, *rate, len(lat), secs,
		float64(len(lat))/secs, sum/float64(len(lat))/1e3, pct(0.5), pct(0.99), pct(0.999),
		float64(after.Misses-before.Misses)/float64(req), fetches,
		float64(after.OriginBytes-before.OriginBytes)/1e6, float64(fetches)/float64(req),
		float64(after.HeapBytes)/1e6, after.StoredObjects, errs.Load())
}

func getStats(proxy string, gc bool) stats {
	url := proxy + "/stats"
	if gc {
		url += "?gc=1"
	}
	resp, err := http.Get(url)
	if err != nil {
		log.Fatal(err)
	}
	defer resp.Body.Close()
	var s stats
	if err := json.NewDecoder(resp.Body).Decode(&s); err != nil {
		log.Fatal(err)
	}
	return s
}
