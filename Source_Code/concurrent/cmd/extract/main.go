// extract turns a decompressed libCacheSim oracleGeneral trace (stdin) into a
// flat file of little-endian uint64 object IDs, one per request.
//
//	zstd -dc cluster53.oracleGeneral.sample10.zst | extract -o cluster53.keys
//
// oracleGeneral record (24 bytes, packed, little-endian):
//
//	uint32 timestamp | uint64 obj_id | uint32 obj_size | int64 next_access_vtime
package main

import (
	"bufio"
	"flag"
	"fmt"
	"io"
	"log"
	"os"
)

func main() {
	out := flag.String("o", "", "output .keys file")
	sizesOut := flag.String("sizes", "", "optional: also write a .sizes file (uint32 object size per request)")
	flag.Parse()
	if *out == "" {
		log.Fatal("usage: extract -o out.keys [-sizes out.sizes] < trace")
	}
	f, err := os.Create(*out)
	if err != nil {
		log.Fatal(err)
	}
	r := bufio.NewReaderSize(os.Stdin, 1<<20)
	w := bufio.NewWriterSize(f, 1<<20)
	var sw *bufio.Writer
	if *sizesOut != "" {
		sf, err := os.Create(*sizesOut)
		if err != nil {
			log.Fatal(err)
		}
		defer sf.Close()
		sw = bufio.NewWriterSize(sf, 1<<20)
	}
	var rec [24]byte
	n := 0
	for {
		if _, err := io.ReadFull(r, rec[:]); err == io.EOF {
			break
		} else if err != nil {
			log.Fatal(err)
		}
		w.Write(rec[4:12])
		if sw != nil {
			sw.Write(rec[12:16])
		}
		n++
	}
	if err := w.Flush(); err != nil {
		log.Fatal(err)
	}
	if sw != nil {
		if err := sw.Flush(); err != nil {
			log.Fatal(err)
		}
	}
	f.Close()
	fmt.Printf("%d requests -> %s\n", n, *out)
}
