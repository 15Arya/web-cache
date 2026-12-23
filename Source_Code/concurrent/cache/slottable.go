package cache

// slotTable maps uint64 keys to int32 slab slots: open addressing with linear
// probing and backward-shift deletion (no tombstones), at most half full.
// It replaces a Go map in the ghost list, where it runs inside the miss lock:
// no hashing of interfaces, no allocation, no pointers for the GC to scan.
// Not safe for concurrent use.
type slotTable struct {
	keys []uint64
	vals []int32 // -1 = empty
	mask uint64
	n    int
}

func newSlotTable(capacity int) slotTable {
	size := 2
	for size < 2*capacity {
		size <<= 1
	}
	t := slotTable{keys: make([]uint64, size), vals: make([]int32, size), mask: uint64(size - 1)}
	for i := range t.vals {
		t.vals[i] = -1
	}
	return t
}

func (t *slotTable) get(key uint64) int32 {
	for i := mix(key) & t.mask; ; i = (i + 1) & t.mask {
		if t.vals[i] < 0 {
			return -1
		}
		if t.keys[i] == key {
			return t.vals[i]
		}
	}
}

// put requires that key is absent and that the table is less than half full.
func (t *slotTable) put(key uint64, v int32) {
	i := mix(key) & t.mask
	for t.vals[i] >= 0 {
		i = (i + 1) & t.mask
	}
	t.keys[i], t.vals[i] = key, v
	t.n++
}

func (t *slotTable) del(key uint64) {
	i := mix(key) & t.mask
	for t.keys[i] != key || t.vals[i] < 0 {
		if t.vals[i] < 0 {
			return
		}
		i = (i + 1) & t.mask
	}
	// shift later entries of the same probe run back into the hole
	for j := (i + 1) & t.mask; t.vals[j] >= 0; j = (j + 1) & t.mask {
		home := mix(t.keys[j]) & t.mask
		// move j to i if its home is not cyclically in (i, j]
		if (j > i && (home <= i || home > j)) || (j < i && home <= i && home > j) {
			t.keys[i], t.vals[i] = t.keys[j], t.vals[j]
			i = j
		}
	}
	t.vals[i] = -1
	t.n--
}
