// origin is the slow backend behind the caching proxy: a stand-in for a
// database or a CDN origin server.
//
//	GET /obj/{key}?size=N   waits -latency, then returns N bytes
//	GET /stats              JSON counters (requests, bytes)
//
// The object size comes from the trace (the load generator passes it along),
// so the bytes served match the real workload. -max-conc limits how many
// fetches it serves at once, like a database with a fixed connection pool;
// extra fetches queue.
package main

import (
	"encoding/json"
	"flag"
	"log"
	"math/rand/v2"
	"net/http"
	"strconv"
	"strings"
	"sync/atomic"
	"time"
)

const maxBody = 4 << 20

func main() {
	addr := flag.String("addr", "127.0.0.1:9001", "listen address")
	latency := flag.Duration("latency", 2*time.Millisecond, "time to produce one object")
	maxConc := flag.Int("max-conc", 0, "max fetches served at once (0 = unlimited)")
	flag.Parse()

	body := make([]byte, maxBody)
	r := rand.New(rand.NewPCG(1, 2))
	for i := range body {
		body[i] = byte(r.Uint32())
	}
	var sem chan struct{}
	if *maxConc > 0 {
		sem = make(chan struct{}, *maxConc)
	}
	var nReq, nBytes atomic.Int64

	http.HandleFunc("/obj/", func(w http.ResponseWriter, req *http.Request) {
		if _, err := strconv.ParseUint(strings.TrimPrefix(req.URL.Path, "/obj/"), 10, 64); err != nil {
			http.Error(w, "bad key", http.StatusBadRequest)
			return
		}
		size, _ := strconv.Atoi(req.URL.Query().Get("size"))
		size = max(1, min(size, maxBody))
		if sem != nil {
			sem <- struct{}{}
		}
		time.Sleep(*latency)
		if sem != nil {
			<-sem
		}
		nReq.Add(1)
		nBytes.Add(int64(size))
		w.Header().Set("Content-Length", strconv.Itoa(size))
		w.Write(body[:size])
	})
	http.HandleFunc("/stats", func(w http.ResponseWriter, _ *http.Request) {
		json.NewEncoder(w).Encode(map[string]int64{"requests": nReq.Load(), "bytes": nBytes.Load()})
	})
	log.Printf("origin on %s, latency %v, max-conc %d", *addr, *latency, *maxConc)
	log.Fatal(http.ListenAndServe(*addr, nil))
}
