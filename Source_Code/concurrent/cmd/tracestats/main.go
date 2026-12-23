// tracestats reads a decompressed oracleGeneral trace (stdin) in one pass and
// writes the traffic statistics used to predict where SIEVE-AD beats LRU
// (extension/tradeoff/analyze_predictors.py):
//
//   - request and object counts, one-hit-wonder ratio, mean object size
//   - histograms (16 log bins per doubling) of the forward reuse distance, in
//     requests, split into an object's FIRST request (distance to its second
//     request) and all LATER requests. "Never requested again" is counted
//     separately.
//
//	zstd -dc wiki_2019t.oracleGeneral.zst | tracestats -name wiki_2019t > wiki_2019t.json
//
// oracleGeneral record (24 bytes, little-endian):
// uint32 timestamp | uint64 obj_id | uint32 obj_size | int64 next_access_vtime
package main

import (
	"bufio"
	"encoding/binary"
	"encoding/json"
	"flag"
	"io"
	"log"
	"math"
	"os"
)

const binsPerOctave = 16
const nBins = 48 * binsPerOctave

func bin(d int64) int {
	b := int(math.Log2(float64(d)) * binsPerOctave)
	if b >= nBins {
		b = nBins - 1
	}
	return b
}

func main() {
	name := flag.String("name", "", "trace name")
	flag.Parse()
	r := bufio.NewReaderSize(os.Stdin, 4<<20)
	type obj struct{ n, size uint32 }
	seen := make(map[uint64]obj, 1<<20) // requests (saturating) and size per object
	var first, later [nBins]int64
	var firstNever, laterNever int64
	var n, sizeSum, backwards int64
	var rec [24]byte
	for ; ; n++ {
		if _, err := io.ReadFull(r, rec[:]); err == io.EOF {
			break
		} else if err != nil {
			log.Fatal(err)
		}
		id := binary.LittleEndian.Uint64(rec[4:12])
		size := binary.LittleEndian.Uint32(rec[12:16])
		sizeSum += int64(size)
		next := int64(binary.LittleEndian.Uint64(rec[16:24]))
		c := seen[id].n
		if c < math.MaxUint32 {
			seen[id] = obj{c + 1, size}
		}
		h, never := &later, &laterNever
		if c == 0 {
			h, never = &first, &firstNever
		}
		switch {
		case next < 0:
			*never++
		case next <= n:
			backwards++ // would mean next_access_vtime is not an absolute index
		default:
			h[bin(next-n)]++
		}
	}
	// Size of objects by popularity: are one-time objects smaller or larger
	// than the objects that are reused?
	var once int64
	var onceBytes, reusedBytes, reusedObjs, popReqBytes, popReqs float64
	for _, o := range seen {
		if o.n == 1 {
			once++
			onceBytes += float64(o.size)
		} else {
			reusedObjs++
			reusedBytes += float64(o.size)
		}
		if o.n >= 10 {
			popReqs += float64(o.n)
			popReqBytes += float64(o.n) * float64(o.size)
		}
	}
	out := map[string]any{
		"trace": *name, "n_req": n, "n_obj": len(seen), "one_hit_objects": once,
		"mean_size_per_req": float64(sizeSum) / float64(n), "bins_per_octave": binsPerOctave,
		"first_hist": first[:], "first_never": firstNever,
		"later_hist": later[:], "later_never": laterNever, "bad_next": backwards,
		"one_hit_mean_size": onceBytes / math.Max(float64(once), 1),
		"reused_mean_size":  reusedBytes / math.Max(reusedObjs, 1),
		// requests to objects asked >= 10 times: their share and mean size
		"popular_req_share":     popReqs / float64(n),
		"popular_req_mean_size": popReqBytes / math.Max(popReqs, 1),
	}
	if err := json.NewEncoder(os.Stdout).Encode(out); err != nil {
		log.Fatal(err)
	}
	log.Printf("%s: %d requests, %d objects, %d bad next_access", *name, n, len(seen), backwards)
}
