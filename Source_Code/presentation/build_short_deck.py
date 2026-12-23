"""Builds the 40-slide presentation (33 main + 7 backup) for a 20-30 minute talk.

Unchanged slides are taken from build_journey_deck.py (the 49-slide version) by their
'# N title' blocks; merged slides are defined here. Run:  python build_short_deck.py
Output: presentation/SIEVE_Final_Presentation.pptx (override with DECK_OUT=...)
"""
import os
import re
from pathlib import Path

import deckkit
from deckkit import *  # noqa: F401,F403

HERE = Path(__file__).resolve().parent
V3 = HERE.parent
OUT = Path(os.environ.get("DECK_OUT", HERE / "SIEVE_Final_Presentation.pptx"))

# ---------- reuse blocks from the long deck ----------
SRC = (HERE / "build_journey_deck.py").read_text(encoding="utf-8")
_heads = list(re.finditer(r"^# (\d+) (.+)$", SRC, flags=re.M))
_end = SRC.index("n = save(OUT)")
BLOCKS = {}
for i, m in enumerate(_heads):
    stop = _heads[i + 1].start() if i + 1 < len(_heads) else _end
    BLOCKS[m.group(2).strip()] = SRC[m.start():stop]

FIG1 = V3 / "experiments/results/figures"
FIG2 = V3 / "extension/results/figures"
FIG3 = V3 / "extension/tradeoff/results/figures"
FIG4 = V3 / "concurrent/results/figures"
NS = dict(vars(deckkit))
NS.update(Path=Path, FIG1=FIG1, FIG2=FIG2, FIG3=FIG3, FIG4=FIG4)
_backup_no = [0]


def reuse(name, replace=None, backup=False):
    code = BLOCKS[name]
    for old, new in (replace or []):
        assert old in code, (name, old[:50])
        code = code.replace(old, new)
    if backup:
        _backup_no[0] += 1
        k = f"Backup B{_backup_no[0]}"
        NS["content"] = lambda sec, kicker, title, dark=False: deckkit.content(None, k, title)
    else:
        NS["content"] = deckkit.content
    exec(code, NS)


# =====================================================================
# 1 BACKGROUND (7)
# =====================================================================
reuse("Title")
reuse("Agenda / journey")
reuse("Motivation")
reuse("Caching basics")
reuse("FIFO / LRU / CLOCK")
reuse("SIEVE")
reuse("Paper claims + research question")

# =====================================================================
# 2 EXTENSION 1 (4)
# =====================================================================
# Setup: traces + tooling
s = content(1, "Extension 1  ·  Testing the claim", "Setup: Nine Real Traces, the Authors' Simulator")
rows = [["Source", "Traces", "Type", "Mean object", "Requests"],
        ["Twitter", "5 clusters", "in-memory key-value", "22 B – 16 KB", "91.8 M"],
        ["Meta", "3", "CDN", "15–25 MB", "230.8 M"],
        ["Wikimedia", "1", "CDN", "23 KB", "207.6 M"]]
table(s, 0.6, 1.9, 7.4, rows, col_w=[1.4, 1.3, 2.0, 1.5, 1.2], size=14, row_h=0.55)
text(s, 0.6, 4.4, 7.4, 2.3, [
    "**libCacheSim**: the SIEVE authors' own C simulator, used **unmodified** (commit 93529a1).",
    "Runs in **WSL Ubuntu 24.04** (it does not build on Windows).",
    "Fully scripted: setup.sh + download_traces.sh (~4.8 GB) + 4 commands reproduce every number.",
], size=16, bullets=True, space=8)
stat(s, 8.4, 1.9, 2.05, 1.5, "530 M", "requests", big_size=30)
stat(s, 10.68, 1.9, 2.05, 1.5, "9", "traces, 3 providers", big_size=30)
label(s, 8.4, 3.6, 4.33, 1.45, ["Two kinds of workload", "small key-value objects (Twitter) and large web "
                                "objects (Meta, Wikimedia)"], fill=TEAL_L, size=16)
label(s, 8.4, 5.25, 4.33, 1.45, ["Same public datasets as the paper", "so our numbers are directly comparable"],
      fill=LIGHT, size=16)
notes(s, "We used nine public traces from three providers, all used by the paper: five Twitter key-value caches "
      "with small objects, and three Meta CDN traces plus one Wikimedia CDN trace with large web objects, 530 "
      "million requests in total. Every run uses libCacheSim, the authors' own simulator, unmodified, so our "
      "numbers follow the paper's method. It runs in WSL, and the whole sweep is scripted.")

reuse("Sweep design")
reuse("Scoreboard")

# Losses + bridge
s = content(1, "Extension 1  ·  Results", "All 22 Losses Are on Three Twitter Traces")
pic(s, FIG1 / "slides/improvement.png", 0.6, 1.75, 8.1, 4.95)
bridge_panel(s, "cluster50 loses 12 times (up to 24% at tiny caches), cluster26 5, cluster53 5. CDN traces never lose.",
             "Why does SIEVE lose there, and can a small change fix it?", 2)
notes(s, "Each line is one trace's improvement over LRU; above zero means SIEVE misses less. The losses are not "
      "spread out: cluster50 has 12, mostly at small caches, with up to 24 percent more misses than LRU; cluster26 "
      "and cluster53 have 5 each. Every Meta and Wikimedia point is a win or a tie. A pattern like this can be "
      "explained, which is what Extension 2 does.")

# =====================================================================
# 3 EXTENSION 2 (6)
# =====================================================================
reuse("Ghost list")
reuse("Diagnosis method")

# Two failure modes
s = content(2, "Extension 2  ·  Diagnose and fix", "Two Failure Modes")
for i, (head, desc, big, small, need) in enumerate([
        ("Mode A: demotion too quick",
         "In a tiny cache the hand sits right next to new objects, so they are evicted before their second request.",
         "87–92%", "of evictions are never-hit objects (cluster50 at 0.01–0.02%)",
         "a full pass of protection for new objects, only when this pattern shows up"),
        ("Mode B: memory too short",
         "One bit protects a useful object for only one pass of the hand; spaced-out reuse is evicted and re-fetched.",
         "up to 38%", "of misses are such re-fetches (cluster50 2–20%, cluster26, cluster53 20–80%)",
         "remember objects that already proved useful, even after eviction")]):
    x = 0.6 + i * 6.18
    shape(s, x, 1.85, 5.95, 4.85, LIGHT)
    text(s, x + 0.3, 2.05, 5.35, 0.45, head, size=21, bold=True, font=HEAD)
    text(s, x + 0.3, 2.6, 5.35, 1.0, desc, size=15, color=MID)
    text(s, x + 0.3, 3.6, 5.35, 0.75, big, size=40, bold=True, font=HEAD, color=RED)
    text(s, x + 0.3, 4.35, 5.35, 0.7, small, size=14, color=NAVY)
    label(s, x + 0.3, 5.25, 5.35, 1.2, ["What it needs", need], fill=TEAL_L, size=16, align=PP_ALIGN.LEFT,
          margin=0.2)
notes(s, "The diagnosis shows two failure modes. Mode A: in a tiny cache the hand is right next to new objects, "
      "so they are evicted before their second request; on cluster50 at the smallest sizes about 90 percent of "
      "evictions are objects never hit. Mode B: SIEVE has one bit, so a useful object is protected for only one "
      "pass of the hand; objects reused with long gaps are evicted and fetched again, up to 38 percent of misses. "
      "Mode A needs protection for new objects, but only when it happens. Mode B needs memory beyond the cache.")

# SIEVE-AD rules + pseudocode
s = content(2, "Extension 2  ·  Diagnose and fix", "SIEVE-AD: One Rule per Failure Mode")
label(s, 0.6, 1.85, 6.0, 1.5, ["Rule 1: ghost re-entry  (fixes Mode B)",
                               "a missing key found in the ghost list comes back with visited = 1"],
      fill=TEAL_L, size=17, align=PP_ALIGN.LEFT, margin=0.25)
label(s, 0.6, 3.55, 6.0, 1.5, ["Rule 2: adaptive protection  (fixes Mode A)",
                               "if many never-hit objects come back, protect new objects; 10% on, 5% off"],
      fill=AMBER_L, size=17, align=PP_ALIGN.LEFT, margin=0.25)
label(s, 0.6, 5.25, 6.0, 1.45, ["Everything else stays SIEVE",
                                "one queue, one hand, one bit; no lock on a hit; ~300 lines of C in libCacheSim"],
      fill=NAVY, color=WHITE, size=17, align=PP_ALIGN.LEFT, margin=0.25)
code(s, 6.9, 1.85, 5.83, 4.85,
     "on miss(x):\n"
     "    evict with the SIEVE hand\n"
     "    if x in ghost:         # Rule 1\n"
     "        insert x, visited = 1\n"
     "    elif protect_new:      # Rule 2\n"
     "        insert x, visited = 1\n"
     "    else:\n"
     "        insert x, visited = 0\n"
     "\n"
     "every 4 x C requests:\n"
     "    r = ghost hits on never-hit\n"
     "        / requests\n"
     "    if r > 10%: protect_new = True\n"
     "    if r <  5%: protect_new = False", size=13)
notes(s, "SIEVE-AD adds one rule per failure mode. Rule one: if a missing object is in the ghost list, it comes "
      "back with its visited bit already set, so it survives one more pass. Rule two: every window of four times "
      "the cache size, measure how often never-hit objects come back; above 10 percent protect new objects, below "
      "5 percent go back to plain SIEVE. The gap is hysteresis, so it does not flip on noise. Eviction is "
      "SIEVE's hand, unchanged, and hits still take no lock. It is about 300 lines of C inside libCacheSim.")

reuse("Results")
reuse("Bridge -> Cost")

# =====================================================================
# 4 COST (3)
# =====================================================================
s = content(3, "Is the fix worth it?", "The Objection: “The Ghost List Doubles Storage”")
shape(s, 0.6, 1.85, 6.0, 2.2, NAVY)
text(s, 0.9, 1.95, 5.4, 0.7, "“", size=54, color=AMBER, font=HEAD, bold=True)
text(s, 0.9, 2.55, 5.4, 1.0, "Show real-world usefulness and the cost: the ghost list doubles storage.",
     size=19, color=WHITE, font=HEAD)
text(s, 0.9, 3.6, 5.4, 0.3, "TA feedback", size=12, color=ICE)
rows = [["Entry", "Bytes", "Made of"], ["Cached object", "size + 32", "value, key, list pointers, hash slot"],
        ["Ghost entry", "16", "key + hash slot, no value"]]
table(s, 0.6, 4.3, 6.0, rows, col_w=[1.8, 1.2, 3.0], size=14, row_h=0.55)
text(s, 0.6, 6.05, 6.0, 0.6, "Same number of entries, but not the same bytes: the cost depends on object size.",
     size=14, color=MID)
text(s, 7.1, 1.85, 5.6, 0.35, "Bytes per entry, Wikimedia", size=14, bold=True, color=MID)
shape(s, 7.1, 2.3, 5.63, 0.6, TEAL)
text(s, 7.25, 2.35, 5.3, 0.5, "cached object  ≈ 23,000 B", size=15, color=WHITE, bold=True, anchor=MSO_ANCHOR.MIDDLE)
shape(s, 7.1, 3.0, 0.08, 0.6, AMBER)
text(s, 7.3, 3.05, 5.0, 0.5, "ghost entry  16 B  (0.07% of the cache)", size=15, color=AMBER, bold=True,
     anchor=MSO_ANCHOR.MIDDLE)
text(s, 7.1, 4.0, 5.6, 0.35, "Bytes per entry, Twitter cluster10", size=14, bold=True, color=MID)
shape(s, 7.1, 4.45, 5.63 * 54 / 70, 0.6, TEAL)
text(s, 7.25, 4.5, 4.0, 0.5, "cached object  54 B", size=15, color=WHITE, bold=True, anchor=MSO_ANCHOR.MIDDLE)
shape(s, 7.1, 5.15, 5.63 * 16 / 70, 0.6, AMBER)
text(s, 8.5, 5.2, 4.2, 0.5, "ghost  16 B  (a real cost)", size=15, color=AMBER, bold=True, anchor=MSO_ANCHOR.MIDDLE)
text(s, 7.1, 6.05, 5.6, 0.5, "Bars to scale within each trace.", size=12, color=GRAY)
notes(s, "Our TA's feedback was to show real-world usefulness and the cost, because the ghost list seems to double "
      "storage. It does have as many entries as the cache, but a ghost entry is only a key and a hash slot, 16 "
      "bytes, while a cached object is its value plus 32 bytes. So the cost depends on object size: against a 23 "
      "kilobyte Wikimedia object it is nothing; against a 22 byte Twitter value it is a real fraction.")

s = content(3, "Is the fix worth it?", "Never Double, and Half the Ghost Is Enough")
bar_chart(s, 0.6, 1.75, 6.0, 4.3, ["cluster10", "cluster45", "cluster26", "cluster53", "cluster50", "wiki_2019t", "meta (CDN)"],
          [("ghost as % of cache memory", [29.6, 21.2, 10.0, 1.1, 0.10, 0.07, 0.0])],
          point_colors={0: RED, 1: RED, 2: AMBER}, number_format='0.0#"%"', gap=45, axis_visible=False,
          label_size=12, max_v=38, title="Ghost memory, % of cache (ghost 1.0×)")
bar_chart(s, 6.73, 1.75, 6.0, 4.3, ["0.05×", "0.1×", "0.25×", "0.5×", "1.0×"],
          [("gap to LRU closed (%)", [34.0, 44.6, 57.0, 69.2, 71.5])], horizontal=False,
          point_colors={3: TEAL, 0: GRAY, 1: GRAY, 2: GRAY, 4: GRAY}, number_format='0.0"%"', gap=55,
          axis_visible=False, label_size=12, max_v=85, title="Gap to LRU closed, by ghost size")
label(s, 0.6, 6.15, 6.0, 0.6, "10–30% only on tiny key-value objects; ≈1% or less elsewhere",
      fill=NAVY, color=WHITE, size=14, bold=True)
label(s, 6.73, 6.15, 6.0, 0.6, "Ghost 0.5× keeps ~97% of the benefit → our default",
      fill=TEAL_L, size=14, bold=True)
notes(s, "Left: the ghost's memory as a share of cache memory at full size. On the three tiny-object Twitter "
      "traces it is 10 to 30 percent; everywhere else about one percent or less, and essentially zero on Meta's "
      "CDN. So it never doubles storage. Right: we shrank the ghost. Half the size still closes 69 percent of the "
      "gap, against 71.5 at full size, about 97 percent of the benefit for half the memory. From here on our "
      "default is a ghost of 0.5 times the cache.")

reuse("Bridge -> Go cache")

# =====================================================================
# 5 GO CACHE (3)
# =====================================================================
s = content(4, "From simulator to real code", "Why LRU Scales Badly, and How Our Go Cache Avoids It")
text(s, 0.6, 1.85, 6.0, 0.35, "LRU: every hit moves a node → one shared lock", size=15, bold=True, color=RED)
for i in range(3):
    label(s, 0.6, 2.3 + i * 0.55, 1.3, 0.42, f"thread {i + 1}", fill=LIGHT, size=13)
    arrow(s, 1.95, 2.51 + i * 0.55, 2.85, 2.85, color=RED, width=1.5)
label(s, 2.9, 2.45, 1.1, 0.8, "lock", fill=RED, color=WHITE, size=15, bold=True)
arrow(s, 4.05, 2.85, 4.55, 2.85, color=RED)
label(s, 4.6, 2.45, 1.3, 0.8, "list", fill=RED_L, size=15, bold=True)
text(s, 0.6, 4.1, 6.0, 0.35, "SIEVE: a hit only sets a bit → no lock", size=15, bold=True, color=GREEN)
for i in range(3):
    label(s, 0.6, 4.55 + i * 0.55, 1.3, 0.42, f"thread {i + 1}", fill=LIGHT, size=13)
    arrow(s, 1.95, 4.76 + i * 0.55, 2.85, 4.76 + i * 0.55, color=GREEN, width=1.5)
    label(s, 2.9, 4.55 + i * 0.55, 1.6, 0.42, "visited = 1", fill=GREEN_L, size=13)
text(s, 0.6, 6.35, 6.0, 0.35, "On a miss, every design takes a lock.", size=12, color=GRAY)
shape(s, 6.9, 1.85, 5.83, 4.85, LIGHT)
text(s, 7.2, 2.05, 5.3, 0.4, "Our Go cache: hits never lock", size=19, bold=True, font=HEAD)
text(s, 7.2, 2.65, 5.3, 3.9, [
    "**Lock-free index**: lookups use atomic pointer reads.",
    "**Quiet hit path**: the visited bit is written only when it changes.",
    "**Sampled counter**: SIEVE-AD counts 1 in 64 requests, so no shared counter on hits.",
    "**Allocation-free ghost**: fixed slab, nothing allocated inside the lock.",
    "**16-way sharding** for every policy, as production caches do.",
], size=15, bullets=True, space=8)
notes(s, "Most requests are hits, so the hit path decides throughput. In LRU every hit moves a node in a shared "
      "list, so all threads queue on one lock. In SIEVE a hit only sets a bit, so threads do not block each "
      "other. We built LRU, SIEVE and SIEVE-AD in Go so that hits never lock: the index is read without a lock, "
      "the bit is written only when it changes, SIEVE-AD samples its counter, and the ghost allocates nothing "
      "inside the lock. Every policy is sharded 16 ways so the comparison is fair.")

reuse("Throughput", replace=[
    ('["SIEVE-AD-sh16: 28.4 Mops/s", "2.6', '["Go = libCacheSim in 32 / 32 cases", "SIEVE-AD-sh16: 28.4 Mops/s, 2.6'),
    (' sharded LRU, and 62% less CPU per request"]', ' LRU, 62% less CPU"]'),
    ('notes(s, "On cluster53', 'notes(s, "First, correctness: the Go cache gives exactly the same miss ratios as libCacheSim in all 32 test cases. "\n      "On cluster53')])
reuse("Bridge -> Real world")

# =====================================================================
# 6 REAL WORLD (6)
# =====================================================================
s = content(5, "Real-world usefulness", "The Demo: Fewer Requests Reach the Origin")
label(s, 0.6, 1.85, 2.1, 0.95, ["loadgen", "real traces, 10K req/s"], fill=LIGHT, size=15)
label(s, 3.3, 1.85, 2.6, 0.95, ["caching proxy", "Go cache, 16 shards"], fill=TEAL, color=WHITE, size=15)
label(s, 6.5, 1.85, 1.7, 0.95, ["origin", "2 ms / fetch"], fill=LIGHT, size=15)
arrow(s, 2.75, 2.32, 3.25, 2.32, color=NAVY)
arrow(s, 5.95, 2.32, 6.45, 2.32, color=RED, dash=True)
bar_chart(s, 0.6, 3.0, 7.6, 3.35, ["Wikimedia 40K", "cluster53 1%", "cluster50 5%"],
          [("SIEVE", [9.4, 4.8, -4.7]), ("SIEVE-AD (ghost 0.5×)", [10.9, 6.3, -0.5])], horizontal=False,
          colors=[BLUE, TEAL], number_format='+0.0"%";-0.0"%"', legend=True, gap=80, axis_visible=False,
          label_size=12, max_v=13, min_v=-7)
text(s, 0.6, 6.4, 7.6, 0.35, "Origin requests saved vs LRU (higher is better); cluster50 at 5% is a tie.",
     size=12, color=GRAY)
stat(s, 8.6, 1.85, 4.13, 1.4, "−10.9%", "origin requests, Wikimedia", color=GREEN, big_size=32)
stat(s, 8.6, 3.4, 4.13, 1.4, "−16.7%", "origin bytes (23.3 → 19.4 GB)", color=GREEN, big_size=32)
stat(s, 8.6, 4.95, 1.98, 1.3, "−3.9%", "median latency", color=GREEN, big_size=24)
stat(s, 10.75, 4.95, 1.98, 1.3, "+14%", "proxy memory", color=AMBER, big_size=24)
text(s, 8.6, 6.38, 4.13, 0.35, "56 runs, 0 errors; matches the simulator to 3 digits", size=12, color=GRAY)
notes(s, "To test real-world usefulness we built an HTTP caching proxy around our Go cache, in front of an origin "
      "that takes 2 milliseconds per fetch, and replayed real traces at 10 thousand requests per second, open "
      "loop. Over 56 runs with no errors, SIEVE-AD cut origin requests on Wikimedia by 10.9 percent and origin "
      "bytes by 16.7 percent, with 3.9 percent lower median latency and about 14 percent more proxy memory. On "
      "cluster53 with a 1 percent cache it saves 6.3 percent; on cluster50 at 5 percent, where plain SIEVE is "
      "worse than LRU, SIEVE-AD brings it back to a tie.")

reuse("Touch-waiters")
reuse("Byte-limited")
reuse("Drop-in")
reuse("Who benefits")
reuse("Bridge -> Verdict")

# =====================================================================
# 7 VERDICT (4)
# =====================================================================
reuse("Limitations")

s = content(6, "Verdict", "Conclusion: Seven Questions, Seven Answers")
qa = [("Background", "SIEVE: one queue, one hand, one bit; simpler than LRU"),
      ("Extension 1", "Beats LRU at most sizes (91/67/22), loses on 3 Twitter traces"),
      ("Extension 2", "Two failure modes → SIEVE-AD closes 71.5% of the gap"),
      ("Cost", "Never double; ghost 0.5× keeps 97%; +2.6% vs LRU at equal memory"),
      ("Go cache", "Matches the simulator 32/32; 2.6× sharded LRU, 62% less CPU"),
      ("Real world", "Wikimedia proxy: −10.9% origin requests, −16.7% bytes"),
      ("Verdict", "Switch if one-hit share > 30%; confirm with a shadow replay")]
for i, (sec, ans) in enumerate(qa):
    y = 1.8 + i * 0.6
    circle(s, 0.6, y, 0.46, str(i + 1), fill=TEAL if i < 6 else AMBER, size=13)
    text(s, 1.25, y + 0.06, 2.2, 0.4, sec, size=15, bold=True)
    label(s, 3.5, y, 9.23, 0.48, ans, fill=LIGHT if i < 6 else AMBER_L, size=14, align=PP_ALIGN.LEFT, margin=0.2,
          radius=0.3)
label(s, 0.6, 6.1, 12.13, 0.62, ["Future scope:  auto-sized ghost  ·  size-aware SIEVE-AD  ·  S3-FIFO ideas  "
                                 "·  per-shard adaptation  ·  production pilot  ·  upstream to libCacheSim"],
      fill=TEAL_L, size=14, bold=True, radius=0.3)
notes(s, "To conclude, one answer per section. SIEVE is simpler than LRU and beats it at most sizes, but loses on "
      "three Twitter traces. We found two failure modes, and SIEVE-AD fixes 71.5 percent of the gap. It never "
      "doubles storage and still wins at equal memory. In real Go code it is much faster than LRU, and in a real "
      "proxy it cuts Wikimedia's origin load by 11 percent. Switch when the one-hit share is high, and confirm "
      "with a shadow replay. Next steps: an auto-sized ghost, a size-aware version for Meta-like traffic, ideas "
      "from S3-FIFO, per-shard adaptation, a production pilot, and contributing the code upstream.")

reuse("References")
reuse("Q&A", replace=[('Backup slides "\n      "follow with the full equal-memory table, the tail-latency investigation, and a map of the code."',
                       'Backup slides "\n      "follow with the pipeline, the full miss-ratio grid, implementation and validation details, the "\n      "per-trace equal-memory table, the tail-latency investigation, and a map of the code."')])

# =====================================================================
# BACKUP (7)
# =====================================================================
reuse("Pipeline", backup=True)
reuse("MRC grid", backup=True)
reuse("Implementation", backup=True)
reuse("Validation", backup=True)
reuse("B1 equal memory per trace", replace=[('content(None, "Backup B1", ', 'content(None, "Backup", ')], backup=True)
reuse("B2 p99", replace=[('content(None, "Backup B2", ', 'content(None, "Backup", ')], backup=True)
reuse("B3 code map", replace=[('content(None, "Backup B3", ', 'content(None, "Backup", '),
                              ('"Path (versions/v3_concurrent_cache/)"', '"Path (Source_Code/)"')], backup=True)

n = save(OUT)
print(f"wrote {OUT} ({n} slides)")
