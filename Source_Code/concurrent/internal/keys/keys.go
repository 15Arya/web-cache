// Package keys loads the flat uint64 key files written by cmd/extract.
package keys

import (
	"encoding/binary"
	"fmt"
	"os"
)

// LoadSizes reads a .sizes file (little-endian uint32 per request).
func LoadSizes(path string) ([]uint32, error) {
	b, err := os.ReadFile(path)
	if err != nil {
		return nil, err
	}
	if len(b)%4 != 0 {
		return nil, fmt.Errorf("%s: size %d is not a multiple of 4", path, len(b))
	}
	s := make([]uint32, len(b)/4)
	for i := range s {
		s[i] = binary.LittleEndian.Uint32(b[4*i:])
	}
	return s, nil
}

func Load(path string) ([]uint64, error) {
	b, err := os.ReadFile(path)
	if err != nil {
		return nil, err
	}
	if len(b)%8 != 0 {
		return nil, fmt.Errorf("%s: size %d is not a multiple of 8", path, len(b))
	}
	ks := make([]uint64, len(b)/8)
	for i := range ks {
		ks[i] = binary.LittleEndian.Uint64(b[8*i:])
	}
	return ks, nil
}
