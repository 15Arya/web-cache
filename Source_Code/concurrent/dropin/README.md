# Drop-in replacement for an LRU cache

`dropin/lru` is SIEVE-AD with **exactly the API of groupcache's LRU package**
(`github.com/golang/groupcache/lru`). groupcache is Google's caching library
for Go, and its `lru` package is a common choice for in-process caches in Go
services. Switching such a service from LRU to SIEVE-AD changes one line:

```go
import "github.com/golang/groupcache/lru"   // before
import "sievecache/dropin/lru"              // after
```

Nothing else changes: the same `New`, `Add`, `Get`, `Remove`, `RemoveOldest`,
`Len`, `Clear` and the `MaxEntries` and `OnEvicted` fields. One field is new and
optional: `GhostRatio` (default 0.5, the size the trade-off study recommends).

## How much code it is

`lru.go` is 166 lines of Go, not counting comments and blank lines, using only
the standard library (`container/list`). The eviction policy is three small
pieces on top of a FIFO list:
1. the SIEVE hand, which skips "visited" objects;
2. a ghost FIFO of evicted keys;
3. a counter that turns "protect new objects" on or off every 4 × cache-size
   requests.

## Tests (`go test ./dropin/lru/`)

* groupcache's own API tests (`TestGet`, `TestRemove`, `TestEvict`) pass
  unchanged, so code written for the LRU package behaves the same.
* SIEVE-specific tests: a visited object survives eviction, a ghost hit
  re-enters protected, removing the object under the hand is safe, and
  `Clear` calls `OnEvicted`.
* `TestMatchesValidatedSieveAD` replays 3M real requests (Twitter cluster53),
  at 2 cache sizes × 2 ghost sizes. It checks that the package makes exactly
  the same decisions as the Go SIEVE-AD in `cache/`, whose miss ratios match
  libCacheSim. So the simulator results apply to this package.
