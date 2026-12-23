//
//  SIEVE-AD: SIEVE with a ghost list, plus diagnostics.
//
//  Built on libCacheSim's Sieve.c. One file, three modes:
//
//    mode=0  plain SIEVE (identical evictions to Sieve.c), but it also keeps
//            a ghost list of recently evicted keys so it can report *why* it
//            misses: how many misses were for an object SIEVE threw out
//            recently, and whether that object had ever been hit.
//    mode=1  SIEVE-G: an object that misses but is found in the ghost list
//            re-enters the cache with its visited bit already set, so the
//            hand skips it once (it has proven it gets reused).
//    mode=2  SIEVE-AD (adaptive): see the comment above SieveAD_adapt.
//
//  The ghost list stores only keys (no data), as a FIFO of size
//  ghost-ratio * cache size.
//
//  params: mode=2,ghost-ratio=1.0,diag=0
//

#include <stdio.h>
#include <string.h>
#include <strings.h>

#include "dataStructure/hashtable/hashtable.h"
#include "libCacheSim/cache.h"
#include "libCacheSim/evictionAlgo.h"

#ifdef __cplusplus
extern "C" {
#endif

#define N_AGE_BUCKET 5
// eviction age of never-hit objects, in units of cache size (insertions)
static const double age_bucket_upper[N_AGE_BUCKET] = {0.25, 0.5, 1.0, 2.0, 1e30};

typedef struct {
  cache_obj_t *q_head;
  cache_obj_t *q_tail;
  cache_obj_t *pointer;

  int mode;
  bool diag;
  double ghost_ratio;
  cache_t *ghost;
  request_t *req_local;

  /* set by find() on a miss that hits the ghost, consumed by insert() */
  bool hit_on_ghost;

  int64_t n_insert;
  int64_t n_evict;

  /* adaptive state (mode 2) */
  int64_t window_len;
  int64_t win_req, win_ghost_new, win_ghost_old;
  int new_obj_freq; /* visited bit given to brand-new objects: 0 or 1 */
  int64_t n_mode_switch;
  int64_t n_win_protect, n_win_total;

  /* diagnostics */
  int64_t n_req, n_miss;
  int64_t n_ghost_hit_new; /* evicted without ever being hit, came back */
  int64_t n_ghost_hit_old; /* had been hit at least once, came back */
  int64_t n_evict_new, n_evict_old;
  int64_t evict_new_age_hist[N_AGE_BUCKET];
  int64_t ghost_hit_new_age_hist[N_AGE_BUCKET];
} SieveAD_params_t;

static const char *DEFAULT_PARAMS = "mode=2,ghost-ratio=1.0,diag=0";

static void SieveAD_free(cache_t *cache);
static bool SieveAD_get(cache_t *cache, const request_t *req);
static cache_obj_t *SieveAD_find(cache_t *cache, const request_t *req,
                                 bool update_cache);
static cache_obj_t *SieveAD_insert(cache_t *cache, const request_t *req);
static cache_obj_t *SieveAD_to_evict(cache_t *cache, const request_t *req);
static void SieveAD_evict(cache_t *cache, const request_t *req);
static bool SieveAD_remove(cache_t *cache, obj_id_t obj_id);
static void SieveAD_parse_params(cache_t *cache, const char *params_str);

static int age_bucket(double age) {
  int b = 0;
  while (age >= age_bucket_upper[b]) b++;
  return b;
}

cache_t *SieveAD_init(const common_cache_params_t ccache_params,
                      const char *cache_specific_params) {
  cache_t *cache =
      cache_struct_init("SieveAD", ccache_params, cache_specific_params);
  cache->cache_init = SieveAD_init;
  cache->cache_free = SieveAD_free;
  cache->get = SieveAD_get;
  cache->find = SieveAD_find;
  cache->insert = SieveAD_insert;
  cache->evict = SieveAD_evict;
  cache->remove = SieveAD_remove;
  cache->to_evict = SieveAD_to_evict;
  cache->obj_md_size = ccache_params.consider_obj_metadata ? 1 : 0;

  cache->eviction_params = my_malloc(SieveAD_params_t);
  memset(cache->eviction_params, 0, sizeof(SieveAD_params_t));
  SieveAD_params_t *params = (SieveAD_params_t *)cache->eviction_params;
  params->req_local = new_request();

  SieveAD_parse_params(cache, DEFAULT_PARAMS);
  if (cache_specific_params != NULL) {
    SieveAD_parse_params(cache, cache_specific_params);
  }

  int64_t ghost_size = (int64_t)(ccache_params.cache_size * params->ghost_ratio);
  if (ghost_size < 1) ghost_size = 1;
  common_cache_params_t ghost_params = ccache_params;
  ghost_params.cache_size = ghost_size;
  ghost_params.hashpower = 16;  // the table grows on demand
  params->ghost = FIFO_init(ghost_params, NULL);

  // adaptation window: a few cache-fulls of requests, at least 1000
  params->window_len = ccache_params.cache_size * 4;
  if (params->window_len < 1000) params->window_len = 1000;

  const char *names[] = {"Sieve-diag", "Sieve-G", "Sieve-AD"};
  snprintf(cache->cache_name, CACHE_NAME_ARRAY_LEN, "%s", names[params->mode]);

  return cache;
}

static void SieveAD_print_diag(cache_t *cache) {
  SieveAD_params_t *p = cache->eviction_params;
  int64_t n_ev = p->n_evict_new + p->n_evict_old;
  if (n_ev == 0 || p->n_miss == 0) return;
  // one line per cache, easy to grep and parse
  fprintf(stderr,
          "DIAG %s size %ld req %ld miss %ld mr %.4f "
          "ghost_new %ld ghost_old %ld ghost_new_frac_of_miss %.4f "
          "ghost_old_frac_of_miss %.4f evict_new_frac %.4f",
          cache->cache_name, (long)cache->cache_size, (long)p->n_req,
          (long)p->n_miss, (double)p->n_miss / p->n_req,
          (long)p->n_ghost_hit_new, (long)p->n_ghost_hit_old,
          (double)p->n_ghost_hit_new / p->n_miss,
          (double)p->n_ghost_hit_old / p->n_miss,
          (double)p->n_evict_new / n_ev);
  fprintf(stderr, " new_age_hist");
  for (int i = 0; i < N_AGE_BUCKET; i++)
    fprintf(stderr, " %.4f",
            p->n_evict_new ? (double)p->evict_new_age_hist[i] / p->n_evict_new
                           : 0.0);
  fprintf(stderr, " ghost_new_age_hist");
  for (int i = 0; i < N_AGE_BUCKET; i++)
    fprintf(stderr, " %.4f",
            p->n_ghost_hit_new
                ? (double)p->ghost_hit_new_age_hist[i] / p->n_ghost_hit_new
                : 0.0);
  fprintf(stderr, " protect_frac %.4f switches %ld\n",
          p->n_win_total ? (double)p->n_win_protect / p->n_win_total : 0.0,
          (long)p->n_mode_switch);
}

static void SieveAD_free(cache_t *cache) {
  SieveAD_params_t *params = cache->eviction_params;
  if (params->diag) SieveAD_print_diag(cache);
  params->ghost->cache_free(params->ghost);
  free_request(params->req_local);
  free(cache->eviction_params);
  cache_struct_free(cache);
}

/*
 * Mode 2 adaptation, run once per window of requests.
 *
 * SIEVE gives a brand-new object only as long as it takes the hand to reach
 * it, which can be almost no time when the hand is near the head. That quick
 * demotion is what makes SIEVE good at dropping one-hit wonders, and it is
 * also what makes it lose to LRU when objects are re-requested a bit later
 * than SIEVE waits. The ghost list tells the two cases apart:
 *
 *   ghost hits on objects evicted *before they were ever hit* ("new")
 *   = SIEVE demoted them too quickly.
 *
 * When those misses are a large share of the window's requests, new objects
 * are inserted with their visited bit set (they survive one pass of the hand,
 * like LRU/FIFO would let them); when they become rare again, we go back to
 * SIEVE's quick demotion. Ghost hits always re-enter with the bit set, as in
 * mode 1.
 */
static void SieveAD_adapt(cache_t *cache, SieveAD_params_t *p) {
  /* The window counts requests: 4 cache-fulls of objects. When objects have
   * real sizes, cache_size is in bytes, so use the number of cached objects
   * instead. (With --ignore-obj-size every object is 1 byte, occupied_byte ==
   * n_obj, and the window stays 4 x cache_size as before.) */
  int64_t window = p->window_len;
  if (cache->occupied_byte > cache->n_obj) {
    window = 4 * cache->n_obj;
    if (window < 1000) window = 1000;
  }
  if (++p->win_req < window) return;
  double new_rate = (double)p->win_ghost_new / p->win_req;
  int old = p->new_obj_freq;
  // hysteresis so we do not flip on noise
  if (p->new_obj_freq == 0 && new_rate > 0.10)
    p->new_obj_freq = 1;
  else if (p->new_obj_freq == 1 && new_rate < 0.05)
    p->new_obj_freq = 0;
  if (old != p->new_obj_freq) p->n_mode_switch++;
  p->n_win_total++;
  p->n_win_protect += p->new_obj_freq;
  p->win_req = p->win_ghost_new = p->win_ghost_old = 0;
}

static bool SieveAD_get(cache_t *cache, const request_t *req) {
  SieveAD_params_t *params = cache->eviction_params;
  params->n_req++;
  bool hit = cache_get_base(cache, req);
  if (!hit) params->n_miss++;
  if (params->mode == 2) SieveAD_adapt(cache, params);
  return hit;
}

static cache_obj_t *SieveAD_find(cache_t *cache, const request_t *req,
                                 bool update_cache) {
  SieveAD_params_t *params = cache->eviction_params;
  cache_obj_t *obj = cache_find_base(cache, req, update_cache);
  if (!update_cache) return obj;

  if (obj != NULL) {
    obj->sieveAD.freq = 1;
    obj->sieveAD.ever_hit = 1;
    return obj;
  }

  /* miss: was it evicted recently? */
  cache_t *ghost = params->ghost;
  cache_obj_t *g = ghost->find(ghost, req, false);
  if (g != NULL) {
    params->hit_on_ghost = true;
    if (g->sieveAD.ever_hit) {
      params->n_ghost_hit_old++;
      params->win_ghost_old++;
    } else {
      params->n_ghost_hit_new++;
      params->win_ghost_new++;
      params->ghost_hit_new_age_hist[age_bucket(
          (double)g->sieveAD.seq / cache->cache_size)]++;
    }
    ghost->remove(ghost, req->obj_id);
  }
  return NULL;
}

static cache_obj_t *SieveAD_insert(cache_t *cache, const request_t *req) {
  SieveAD_params_t *params = cache->eviction_params;
  cache_obj_t *obj = cache_insert_base(cache, req);
  prepend_obj_to_head(&params->q_head, &params->q_tail, obj);

  int freq = 0;
  if (params->mode >= 1 && params->hit_on_ghost) freq = 1;
  if (params->mode == 2 && params->new_obj_freq) freq = 1;
  obj->sieveAD.freq = freq;
  obj->sieveAD.ever_hit = 0;
  obj->sieveAD.seq = params->n_insert++;
  params->hit_on_ghost = false;
  return obj;
}

/* same hand walk as Sieve.c, without moving the hand */
static cache_obj_t *SieveAD_to_evict(cache_t *cache, const request_t *req) {
  SieveAD_params_t *params = cache->eviction_params;
  cache_obj_t *obj = params->pointer == NULL ? params->q_tail : params->pointer;
  int64_t n = 0, n_obj = cache->get_n_obj(cache);
  while (obj->sieveAD.freq > 0 && n++ < 2 * n_obj) {
    obj = obj->queue.prev == NULL ? params->q_tail : obj->queue.prev;
  }
  return obj;
}

static void SieveAD_evict(cache_t *cache, const request_t *req) {
  SieveAD_params_t *params = cache->eviction_params;

  cache_obj_t *obj = params->pointer == NULL ? params->q_tail : params->pointer;
  while (obj->sieveAD.freq > 0) {
    obj->sieveAD.freq -= 1;
    obj = obj->queue.prev == NULL ? params->q_tail : obj->queue.prev;
  }
  params->pointer = obj->queue.prev;

  /* bookkeeping before the object is freed */
  bool ever_hit = obj->sieveAD.ever_hit;
  if (ever_hit) {
    params->n_evict_old++;
  } else {
    params->n_evict_new++;
    double age = (double)(params->n_insert - obj->sieveAD.seq) / cache->cache_size;
    params->evict_new_age_hist[age_bucket(age)]++;
  }

  /* remember the key in the ghost FIFO; for never-hit objects, seq holds
   * how long they lived in the cache (in insertions) */
  int64_t lived = params->n_insert - obj->sieveAD.seq;
  copy_cache_obj_to_request(params->req_local, obj);
  cache_t *ghost = params->ghost;
  ghost->get(ghost, params->req_local);
  cache_obj_t *g = ghost->find(ghost, params->req_local, false);
  if (g != NULL) {
    g->sieveAD.ever_hit = ever_hit;
    g->sieveAD.seq = lived;
  }

  params->n_evict++;
  remove_obj_from_list(&params->q_head, &params->q_tail, obj);
  cache_evict_base(cache, obj, true);
}

static bool SieveAD_remove(cache_t *cache, obj_id_t obj_id) {
  SieveAD_params_t *params = cache->eviction_params;
  cache_obj_t *obj = hashtable_find_obj_id(cache->hashtable, obj_id);
  if (obj == NULL) return false;
  if (obj == params->pointer) params->pointer = obj->queue.prev;
  remove_obj_from_list(&params->q_head, &params->q_tail, obj);
  cache_remove_obj_base(cache, obj, true);
  return true;
}

static void SieveAD_parse_params(cache_t *cache, const char *params_str_in) {
  SieveAD_params_t *params = cache->eviction_params;
  char *params_str = strdup(params_str_in);
  char *old = params_str;
  while (params_str != NULL && params_str[0] != '\0') {
    char *key = strsep(&params_str, "=");
    char *value = strsep(&params_str, ",");
    while (params_str != NULL && *params_str == ' ') params_str++;
    if (strcasecmp(key, "mode") == 0) {
      params->mode = atoi(value);
      if (params->mode < 0 || params->mode > 2) {
        ERROR("SieveAD: mode must be 0, 1 or 2\n");
      }
    } else if (strcasecmp(key, "ghost-ratio") == 0) {
      params->ghost_ratio = strtod(value, NULL);
    } else if (strcasecmp(key, "diag") == 0) {
      params->diag = atoi(value) != 0;
    } else {
      ERROR("SieveAD does not have parameter %s\n", key);
    }
  }
  free(old);
}

#ifdef __cplusplus
}
#endif
