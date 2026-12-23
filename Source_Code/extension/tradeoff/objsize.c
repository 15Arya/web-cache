// Object-size statistics of an oracleGeneral trace, read from stdin
// (decompress first: zstd -dc trace.zst | ./objsize).
//
// oracleGeneral record (24 bytes, packed):
//   uint32 clock_time; uint64 obj_id; uint32 obj_size; int64 next_access_vtime
//
// Prints: n_req n_obj mean_size_per_request mean_size_per_object
// (per-object mean uses each object's first-seen size).
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#pragma pack(push, 1)
typedef struct {
  uint32_t t;
  uint64_t id;
  uint32_t size;
  int64_t next;
} rec_t;
#pragma pack(pop)

static uint64_t *tab;
static uint64_t cap, used;

static uint64_t mix(uint64_t x) {
  x ^= x >> 33; x *= 0xff51afd7ed558ccdULL;
  x ^= x >> 33; x *= 0xc4ceb9fe1a85ec53ULL;
  return x ^ (x >> 33);
}

// returns 1 if newly inserted. key 0 is stored as ~0 (0 marks an empty slot).
static int insert(uint64_t k) {
  if (k == 0) k = ~0ULL;
  uint64_t i = mix(k) & (cap - 1);
  while (tab[i]) {
    if (tab[i] == k) return 0;
    i = (i + 1) & (cap - 1);
  }
  tab[i] = k;
  used++;
  return 1;
}

static void grow(void) {
  uint64_t *old = tab, oc = cap;
  cap *= 2;
  tab = calloc(cap, sizeof(uint64_t));
  if (!tab) { fprintf(stderr, "out of memory\n"); exit(1); }
  used = 0;
  for (uint64_t i = 0; i < oc; i++)
    if (old[i]) insert(old[i] == ~0ULL ? 0 : old[i]);
  free(old);
}

int main(void) {
  cap = 1ULL << 22;
  tab = calloc(cap, sizeof(uint64_t));
  static rec_t buf[1 << 16];
  uint64_t n_req = 0, n_obj = 0;
  double sum_req = 0, sum_obj = 0;
  size_t n;
  while ((n = fread(buf, sizeof(rec_t), 1 << 16, stdin)) > 0) {
    for (size_t j = 0; j < n; j++) {
      n_req++;
      sum_req += buf[j].size;
      if (used * 2 > cap) grow();
      if (insert(buf[j].id)) {
        n_obj++;
        sum_obj += buf[j].size;
      }
    }
  }
  printf("%llu %llu %.2f %.2f\n", (unsigned long long)n_req,
         (unsigned long long)n_obj, sum_req / n_req, sum_obj / n_obj);
  return 0;
}
