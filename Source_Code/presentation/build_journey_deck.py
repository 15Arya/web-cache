"""Builds the final 'journey' presentation (48 slides, speaker notes on every slide).

Run from anywhere:  python build_journey_deck.py
Output: presentation/SIEVE_Final_Presentation.pptx
"""
from pathlib import Path

from deckkit import *  # noqa: F401,F403

V3 = Path(__file__).resolve().parent.parent
FIG1 = V3 / "experiments/results/figures"
FIG2 = V3 / "extension/results/figures"
FIG3 = V3 / "extension/tradeoff/results/figures"
FIG4 = V3 / "concurrent/results/figures"
import os
OUT = Path(os.environ.get("DECK_OUT", Path(__file__).resolve().parent / "SIEVE_Final_Presentation_long.pptx"))

# =====================================================================
# SECTION 1 - BACKGROUND
# =====================================================================

# 1 Title
s = content(None, "NSDI '24 Best Paper  ·  Final project presentation", "", dark=True)
text(s, 0.9, 1.7, 11.5, 1.2, "From SIEVE to SIEVE-AD", size=54, color=WHITE, bold=True, font=HEAD)
text(s, 0.9, 2.85, 11.0, 1.0, "Testing a simple cache-eviction algorithm, fixing where it loses, "
     "and showing the fix is worth deploying", size=22, color=ICE)
for i, name in enumerate(SECTIONS):
    x = 0.9 + i * 1.62
    circle(s, x, 4.35, 0.5, str(i + 1), fill=TEAL if i in (1, 2) else RGBColor(0x2B, 0x3A, 0x5C), size=15)
    text(s, x - 0.3, 4.95, 1.1, 0.3, name, size=12, color=WHITE, align=PP_ALIGN.CENTER)
    if i < 6:
        line(s, x + 0.55, 4.6, x + 1.57, 4.6, color=RGBColor(0x3A, 0x48, 0x66), width=1.5)
text(s, 0.9, 5.75, 3.2, 0.3, "Aryan Rana", size=18, color=WHITE, bold=True)
text(s, 0.9, 6.07, 3.2, 0.3, "2026MCS2489", size=14, color=ICE)
text(s, 4.2, 5.75, 3.2, 0.3, "Soham Malvadkar", size=18, color=WHITE, bold=True)
text(s, 4.2, 6.07, 3.2, 0.3, "2026MCS2493", size=14, color=ICE)
text(s, 7.6, 5.8, 5.1, 0.6, "Based on Zhang, Yang, Yue, Vigfusson & Rashmi, "
     "“SIEVE is Simpler than LRU”, USENIX NSDI 2024", size=12, color=ICE)
notes(s, "Good morning. We are Aryan and Soham. Our project starts from the NSDI 2024 best paper, SIEVE is "
      "Simpler than LRU. The talk follows the path we actually took, in seven sections: background, then a "
      "test of the paper's claim, then a fix for where SIEVE loses, then the cost of that fix, then a real "
      "concurrent implementation, a real-world demo, and finally our verdict. Each section ends with the "
      "question that the next section answers.")

# 2 Agenda / journey
s = content(0, "Roadmap", "Our Journey in Seven Questions")
stops = [
    ("Background", "What is SIEVE and what does the paper claim?"),
    ("Extension 1", "Does SIEVE really beat LRU at every cache size?"),
    ("Extension 2", "Why does SIEVE lose, and can we fix it?"),
    ("Cost", "Is the fix worth its extra memory?"),
    ("Go cache", "Is it fast in a real multithreaded cache?"),
    ("Real world", "Would a service provider gain from it?"),
    ("Verdict", "Who should switch, and what is left?"),
]
line(s, 1.15, 2.55, 12.2, 2.55, color=LINE, width=3)
for i, (name, q) in enumerate(stops):
    x = 0.6 + i * 1.75
    circle(s, x + 0.3, 2.2, 0.7, str(i + 1), fill=TEAL if i in (1, 2) else NAVY, size=18)
    text(s, x - 0.05, 3.1, 1.6, 0.35, name, size=15, color=NAVY, bold=True, align=PP_ALIGN.CENTER)
    text(s, x - 0.05, 3.5, 1.6, 1.4, q, size=13, color=MID, align=PP_ALIGN.CENTER)
label(s, 0.6, 5.35, 12.13, 1.2,
      ["Each section ends with the question the next one answers",
       "Paper recap (1)  →  our measurement study (2)  →  our algorithm (3)  →  "
       "its cost (4)  →  real code (5)  →  real traffic (6)  →  verdict (7)"],
      fill=TEAL_L, color=NAVY, size=16)
notes(s, "This is the whole talk on one slide. Section 1 recaps the paper. Section 2 is Extension 1, our "
      "measurement of SIEVE against LRU across 20 cache sizes. It found places where SIEVE loses, so Section 3, "
      "Extension 2, diagnoses why and builds SIEVE-AD. That fix adds a ghost list, so Section 4 asks what it "
      "costs. Sections 5 and 6 move from the simulator to real code and real traffic. Section 7 is the verdict.")

# 3 Motivation
s = content(0, "Introduction", "Every Cache Miss Costs Someone Money")
label(s, 0.6, 1.95, 2.0, 1.0, ["Client", "browser / app"], fill=LIGHT, size=17)
label(s, 3.6, 1.95, 2.2, 1.0, ["Cache", "CDN / proxy / KV"], fill=TEAL, color=WHITE, size=17)
label(s, 6.8, 1.95, 2.0, 1.0, ["Origin", "backend server"], fill=LIGHT, size=17)
arrow(s, 2.65, 2.45, 3.55, 2.45, color=NAVY)
arrow(s, 5.85, 2.45, 6.75, 2.45, color=RED, dash=True)
text(s, 5.85, 2.0, 0.95, 0.3, "on a miss", size=12, color=RED, align=PP_ALIGN.CENTER)
label(s, 0.6, 3.35, 3.95, 1.2, ["Hit", "served from the cache: fast, no backend work"], fill=GREEN_L, size=16)
label(s, 4.85, 3.35, 3.95, 1.2, ["Miss", "fetched from the origin: slow, uses bandwidth and servers"],
      fill=RED_L, size=16)
text(s, 0.6, 4.85, 8.2, 1.9, [
    "Caches are limited: when one is full, the **eviction algorithm** decides what to throw out.",
    "A better eviction decision means fewer misses, so less backend load, lower latency and lower cost.",
    "Most deployed caches still evict with **LRU** or FIFO.",
], size=16, bullets=True)
stat(s, 9.3, 1.95, 3.43, 1.45, "18,000", "Netflix cache servers (≈14 PB)")
stat(s, 9.3, 3.55, 3.43, 1.45, "100s of TB", "of DRAM cache at Twitter", big_size=30)
stat(s, 9.3, 5.15, 3.43, 1.45, "1–3%", "fewer misses already saves real money at this scale",
     color=AMBER)
notes(s, "A cache sits between clients and a slow origin. A hit is served immediately. A miss goes to the "
      "origin, which is slow and costs bandwidth and servers. Caches are limited in size, so the eviction "
      "algorithm decides what to throw out. At the scale of Netflix or Twitter, even a few percent fewer misses "
      "saves real money. Our whole project is about making that eviction decision better.")

# 4 Objectives
s = content(0, "Objectives", "What We Set Out to Do")
objs = [
    ("1", "Test the claim", "Measure SIEVE against LRU at 20 cache sizes on 9 real traces, not just the paper's 2 sizes.", "Extension 1"),
    ("2", "Diagnose and fix", "Find out why SIEVE loses where it does, and design a small fix: SIEVE-AD.", "Extension 2"),
    ("3", "Justify the cost", "Measure what the fix costs in memory and compare at equal memory.", "Cost"),
    ("4", "Prove it in practice", "Build a concurrent cache and a caching proxy; replay real traffic.", "Go cache + Real world"),
]
for i, (n, head, body, sec) in enumerate(objs):
    x = 0.6 + i * 3.08
    shape(s, x, 1.95, 2.85, 4.4, LIGHT)
    circle(s, x + 0.3, 2.25, 0.65, n, fill=TEAL, size=20)
    text(s, x + 0.3, 3.1, 2.3, 0.5, head, size=19, color=NAVY, bold=True, font=HEAD)
    text(s, x + 0.3, 3.65, 2.3, 1.9, body, size=15, color=MID)
    label(s, x + 0.3, 5.7, 2.25, 0.38, sec, fill=WHITE, color=TEAL, size=12, bold=True, radius=0.5, line=LINE)
notes(s, "We had four goals. One: test the paper's claim at many cache sizes. Two: where SIEVE loses, find out "
      "why and fix it. Three: the fix costs memory, so measure that and compare fairly at equal memory. Four: show "
      "it works outside a simulator, in a real concurrent cache and a real caching proxy. Each goal is one or two "
      "sections of the talk.")

# 5 Caching basics
s = content(0, "Background", "Caching Basics: Hits, Misses, Working Set")
seq = ["A", "B", "A", "C", "A", "B", "D", "A", "B", "D"]
hit = [0, 0, 1, 0, 1, 1, 0, 1, 1, 1]
text(s, 0.6, 1.85, 8, 0.35, "Example: 10 requests to a cache that holds 3 objects", size=15, color=MID)
for i, (k, h_) in enumerate(zip(seq, hit)):
    label(s, 0.6 + i * 0.78, 2.3, 0.65, 0.65, k, fill=GREEN_L if h_ else RED_L, size=18, bold=True,
          line=GREEN if h_ else RED)
    text(s, 0.6 + i * 0.78, 3.0, 0.65, 0.3, "hit" if h_ else "miss", size=11, color=GREEN if h_ else RED,
         align=PP_ALIGN.CENTER)
label(s, 0.6, 3.65, 7.6, 1.0, ["miss ratio = misses ÷ requests = 4 ÷ 10 = 40%",
                               "lower is better; every result in this talk is a miss ratio"],
      fill=NAVY, color=WHITE, size=19)
text(s, 0.6, 4.95, 7.6, 1.8, [
    "**Working set**: the number of distinct objects in a trace. We size caches as a % of it.",
    "**One-hit wonders**: objects requested once and never again; common in web traffic.",
    "**Skew**: a few objects get most requests (Zipf-like popularity).",
], size=16, bullets=True)
shape(s, 8.75, 1.85, 3.98, 4.9, LIGHT)
text(s, 9.05, 2.05, 3.4, 0.4, "Two ideas behind SIEVE", size=17, bold=True, font=HEAD)
text(s, 9.05, 2.6, 3.4, 1.8, ["**Lazy promotion**", "on a hit, only mark the object; decide at eviction time "
                              "→ cheap hits, no lock"], size=15, color=NAVY)
text(s, 9.05, 4.3, 3.4, 1.8, ["**Quick demotion**", "evict new, unpopular objects fast → room for the "
                              "popular ones"], size=15, color=NAVY)
notes(s, "A quick vocabulary slide. Miss ratio is misses divided by requests; in this example it is 40 percent. "
      "The working set is the number of distinct objects in a trace, and we always give cache size as a percent "
      "of it. Web traffic has many one-hit wonders and is skewed. The paper argues a good algorithm needs two "
      "things: lazy promotion, meaning hits do almost no work, and quick demotion, meaning new objects that are "
      "not reused get evicted quickly.")

# 6 FIFO / LRU / CLOCK
s = content(0, "Background", "Three Classic Eviction Algorithms")
algos = [
    ("FIFO", "Evict the oldest object. A hit does nothing.", "very cheap", "evicts popular objects too", ["E", "D", "C", "B", "A"]),
    ("LRU", "On every hit, move the object to the front.", "keeps popular objects", "every hit rewrites a shared list under a lock", ["C", "E", "D", "B", "A"]),
    ("CLOCK", "Set a bit on hit; at eviction, survivors with the bit go back to the front.", "cheap hits", "survivors re-enter at the front, so new objects wait longer", ["E", "D", "C", "B", "A"]),
]
for i, (name, rule, pro, con, q) in enumerate(algos):
    x = 0.6 + i * 4.1
    shape(s, x, 1.9, 3.85, 4.85, LIGHT)
    text(s, x + 0.25, 2.05, 3.4, 0.45, name, size=22, bold=True, font=HEAD, color=TEAL)
    for j, k in enumerate(q):
        fill = TEAL if (name == "LRU" and j == 0) else WHITE
        label(s, x + 0.25 + j * 0.68, 2.65, 0.58, 0.58, k, fill=fill, color=WHITE if fill == TEAL else NAVY,
              size=16, bold=True, line=LINE)
    text(s, x + 0.25, 3.3, 1.5, 0.3, "head (new)", size=11, color=GRAY)
    text(s, x + 2.1, 3.3, 1.5, 0.3, "tail (old)", size=11, color=GRAY, align=PP_ALIGN.RIGHT)
    text(s, x + 0.25, 3.75, 3.4, 1.1, rule, size=15, color=NAVY)
    text(s, x + 0.25, 4.95, 3.4, 0.7, ["+ " + pro], size=14, color=GREEN, bold=True)
    text(s, x + 0.25, 5.55, 3.4, 1.0, ["− " + con], size=14, color=RED, bold=True)
notes(s, "FIFO evicts the oldest object and does nothing on a hit: cheap, but it also throws out popular "
      "objects. LRU moves an object to the front on every hit, which keeps popular objects but means every hit "
      "changes a shared list, so with many threads it needs a lock. CLOCK sets a bit on a hit and gives survivors "
      "a second chance by moving them back to the front. SIEVE, next slide, also uses one bit, but it does not move "
      "survivors.")

# 7 SIEVE
s = content(0, "The paper's algorithm", "SIEVE: One Queue, One Hand, One Bit")
keys = ["G", "F", "E", "D", "C", "B", "A"]
vis = [0, 1, 0, 0, 1, 1, 0]
for j, (k, v) in enumerate(zip(keys, vis)):
    x = 0.6 + j * 1.05
    label(s, x, 2.3, 0.85, 0.85, k, fill=TEAL_L if v else WHITE, size=20, bold=True, line=TEAL if v else LINE)
    text(s, x, 3.2, 0.85, 0.3, f"visited={v}", size=11, color=TEAL if v else GRAY, align=PP_ALIGN.CENTER)
text(s, 0.6, 1.9, 2, 0.3, "head (new)", size=12, color=GRAY)
text(s, 5.9, 1.9, 2, 0.3, "tail (old)", size=12, color=GRAY, align=PP_ALIGN.RIGHT)
arrow(s, 5.3, 4.15, 5.3, 3.55, color=AMBER, width=3)
text(s, 4.7, 4.2, 1.2, 0.3, "hand", size=14, color=AMBER, bold=True, align=PP_ALIGN.CENTER)
label(s, 0.6, 4.75, 3.5, 1.95, ["On a hit", "set visited = 1. Nothing moves, no lock on the list."],
      fill=GREEN_L, size=17, align=PP_ALIGN.LEFT, margin=0.25)
label(s, 4.35, 4.75, 3.65, 1.95, ["On a miss (cache full)", "hand walks toward the head: visited=1 → clear it, "
                                  "keep going; visited=0 → evict. New object enters at the head."],
      fill=AMBER_L, size=17, align=PP_ALIGN.LEFT, margin=0.25)
shape(s, 8.6, 1.9, 4.13, 4.8, NAVY)
text(s, 8.9, 2.1, 3.6, 0.35, "WHY IT WORKS", size=12, color=ICE, bold=True)
text(s, 8.9, 2.55, 3.6, 4.0, [
    "Survivors stay where they are, so new objects sit right next to the hand and are judged quickly "
    "(**quick demotion**).",
    "Hits only set a bit (**lazy promotion**), so many threads can hit at once.",
    "**Zero** tuning parameters; under 20 lines to add to a library.",
], size=15, color=WHITE, bullets=True)
notes(s, "SIEVE keeps one FIFO queue, one visited bit per object, and a pointer called the hand. On a hit it "
      "sets the bit and nothing else, so no list lock is needed. On a miss with a full cache, the hand looks at "
      "the object it points to. If the bit is 1, it clears it and moves one step toward the head. The first "
      "object with bit 0 is evicted, and the new object goes in at the head. Unlike CLOCK, survivors stay in "
      "place, so new objects reach the hand quickly. That is quick demotion.")

# 8 Paper claims + research question
s = content(0, "The paper's claims", "What the Paper Claims, and What It Left Open")
stat(s, 0.6, 1.9, 2.85, 1.55, "18.8%", "mean miss reduction vs FIFO (LRU: 12.6%)")
stat(s, 3.6, 1.9, 2.85, 1.55, "45%", "of 1,559 traces: SIEVE has the lowest miss ratio")
stat(s, 0.6, 3.6, 2.85, 1.55, "2×", "throughput of an optimized LRU at 16 threads")
stat(s, 3.6, 3.6, 2.85, 1.55, "<20", "lines to add SIEVE to 5 production libraries")
text(s, 0.6, 5.35, 5.9, 0.6, "Source: Zhang et al., NSDI '24 (1,559 traces from 7 datasets).", size=12, color=GRAY)
shape(s, 6.9, 1.9, 5.83, 4.8, TEAL_L)
text(s, 7.2, 2.1, 5.3, 0.35, "THE GAP WE NOTICED", size=12, color=TEAL, bold=True)
text(s, 7.2, 2.5, 5.3, 1.3, "Miss ratios are reported at mainly two cache sizes: 0.1% and 10% of the working set. "
     "The authors note SIEVE can be worse at very small caches, but never map where.", size=16)
for j, (lab, xv) in enumerate([("0.01%", 0), ("0.1%", 1), ("1%", 2), ("10%", 3), ("80%", 4)]):
    x = 7.35 + j * 1.2
    circle(s, x, 4.05, 0.38, "", fill=TEAL if lab in ("0.1%", "10%") else WHITE, line=TEAL)
    text(s, x - 0.3, 4.5, 1.0, 0.3, lab, size=12, align=PP_ALIGN.CENTER, color=NAVY)
line(s, 7.75, 4.24, 12.1, 4.24, color=TEAL, width=1)
label(s, 7.2, 5.1, 5.3, 1.3, ["Our research question", "How does SIEVE's advantage over LRU change with cache size? "
                              "Where does it start, peak and fade?"], fill=NAVY, color=WHITE, size=17,
      align=PP_ALIGN.LEFT, margin=0.2)
notes(s, "The paper tested 1,559 traces. On average SIEVE reduced misses more than much more complex algorithms, "
      "it was the best on 45 percent of traces, it doubled LRU's throughput at 16 threads, and it took under 20 "
      "lines to add to real libraries. The gap: miss ratios are reported at mainly two sizes, 0.1 and 10 percent. "
      "A team sizing a cache needs to know if SIEVE is right at its size. That is our research question, and it "
      "is what Extension 1 answers.")

# =====================================================================
# SECTION 2 - EXTENSION 1 : testing the claim
# =====================================================================

# 9 Traces
s = content(1, "Extension 1  ·  Testing the claim", "Nine Real Production Traces")
rows = [["Trace", "Source", "Type", "Requests", "Objects"],
        ["cluster10", "Twitter", "in-memory KV", "13.9 M", "7.0 M"],
        ["cluster26", "Twitter", "in-memory KV", "15.5 M", "1.2 M"],
        ["cluster45", "Twitter", "in-memory KV", "22.3 M", "6.5 M"],
        ["cluster50", "Twitter", "in-memory KV", "14.0 M", "0.27 M"],
        ["cluster53", "Twitter", "in-memory KV", "26.1 M", "0.73 M"],
        ["meta_reag", "Meta", "CDN", "45.6 M", "12.3 M"],
        ["meta_rnha", "Meta", "CDN", "96.7 M", "35.0 M"],
        ["meta_rprn", "Meta", "CDN", "88.5 M", "29.0 M"],
        ["wiki_2019t", "Wikimedia", "CDN", "207.6 M", "18.4 M"]]
table(s, 0.6, 1.9, 7.6, rows, col_w=[1.65, 1.4, 1.75, 1.4, 1.4], size=14, row_h=0.47)
stat(s, 8.7, 1.9, 1.9, 1.5, "9", "traces")
stat(s, 10.83, 1.9, 1.9, 1.5, "3", "providers")
label(s, 8.7, 3.6, 4.03, 1.45, ["Two kinds of workload", "small key-value objects (Twitter) and large web "
                                "objects (Meta, Wikimedia CDN)"], fill=TEAL_L, size=16)
label(s, 8.7, 5.25, 4.03, 1.45, ["Same public datasets as the paper", "so our numbers are directly comparable"],
      fill=LIGHT, size=16)
notes(s, "We used nine traces from three providers, all public and all used by the paper. Five are Twitter's "
      "in-memory key-value caches, with small objects. Three are Meta CDN traces and one is Wikimedia's CDN, "
      "with large web objects. They range from 14 million to over 200 million requests. Having both kinds of "
      "workload turns out to matter a lot later.")

# 10 libCacheSim & setup
s = content(1, "Extension 1  ·  Testing the claim", "Tooling: the Authors' Own Simulator")
text(s, 0.6, 1.95, 6.3, 3.2, [
    "**libCacheSim**: the C cache simulator written by the SIEVE authors. It replays a trace through an "
    "algorithm and reports the miss ratio.",
    "We used it **unmodified** (commit 93529a1) for the sweep, so our numbers match the paper's methodology.",
    "It does not build natively on Windows, so everything runs in **WSL Ubuntu 24.04**.",
    "Raw traces are ~4.8 GB; a script downloads and resumes them.",
], size=16, bullets=True, space=10)
steps = [("setup.sh", "build libCacheSim + Python venv"), ("download_traces.sh", "fetch 9 traces (~4.8 GB)"),
         ("cachesim", "one run = trace × algorithm × size")]
for i, (a, b) in enumerate(steps):
    y = 1.95 + i * 1.6
    label(s, 7.6, y, 5.13, 1.15, [a, b], fill=NAVY if i == 2 else LIGHT, color=WHITE if i == 2 else NAVY,
          size=17, font=BODY)
    if i < 2:
        arrow(s, 10.17, y + 1.18, 10.17, y + 1.55, color=TEAL)
label(s, 0.6, 5.55, 6.3, 1.1, "Fully scripted: setup.sh + 4 commands reproduce every number and figure",
      fill=TEAL_L, size=16, bold=True)
notes(s, "We ran everything in libCacheSim, the simulator written by the SIEVE authors. For the sweep we did not "
      "change it at all, so our results use exactly the paper's method. It needs Linux, so we used WSL on "
      "Windows. setup.sh builds the simulator, download_traces.sh fetches the 4.8 gigabytes of traces, and each "
      "cachesim call is one simulation.")

# 11 Sweep design
s = content(1, "Extension 1  ·  Testing the claim", "Experimental Design: 720 Simulations")
for i, (big, small) in enumerate([("9", "traces"), ("4", "algorithms"), ("20", "cache sizes"), ("720", "simulations")]):
    x = 0.6 + i * 3.1
    stat(s, x, 1.9, 2.5, 1.6, big, small, fill=NAVY if i == 3 else LIGHT, color=AMBER if i == 3 else TEAL,
         small_color=WHITE if i == 3 else NAVY, big_size=40, small_size=15)
    if i < 3:
        text(s, x + 2.52, 2.35, 0.55, 0.6, "×" if i < 2 else "=", size=30, color=GRAY, align=PP_ALIGN.CENTER)
text(s, 0.6, 3.85, 6.0, 2.9, [
    "**Algorithms**: SIEVE vs LRU is the main comparison; FIFO and CLOCK are reference points.",
    "**Sizes**: 0.01% → 80% of each trace's working set, log-spaced so small caches get detail.",
    "**Metric**: miss ratio at every (trace, size) point.",
], size=16, bullets=True, space=10)
shape(s, 6.9, 3.85, 5.83, 2.85, LIGHT)
text(s, 7.2, 4.0, 5.3, 0.35, "HOW WE SCORE A POINT", size=12, color=TEAL, bold=True)
text(s, 7.2, 4.4, 5.3, 0.7, "improvement = (LRU − SIEVE) ÷ LRU", size=18, font=MONO, color=NAVY, bold=True)
for j, (lab, rng, col) in enumerate([("SIEVE wins", "> +1%", GREEN), ("Tie", "within ±1%", GRAY),
                                       ("LRU wins", "< −1%", RED)]):
    label(s, 7.2 + j * 1.8, 5.2, 1.65, 0.95, [lab, rng], fill=col, color=WHITE, size=15)
text(s, 7.2, 6.25, 5.3, 0.4, "The ±1% band stops noise from counting as a win.", size=12, color=MID)
notes(s, "Nine traces, four algorithms, twenty sizes: 720 simulations. Sizes go from 0.01 to 80 percent of the "
      "working set, spaced on a log scale. The paper reports two sizes; we have twenty, so we get a full curve. "
      "We score each point by relative improvement over LRU. If LRU misses 50 percent and SIEVE 45 percent, "
      "SIEVE is 10 percent better. Within plus or minus one percent counts as a tie.")

# 12 Pipeline
s = content(1, "Extension 1  ·  Testing the claim", "Our Pipeline, End to End")
pipe = [("run_sweep.py", "720 runs → miss_ratios.csv"), ("analyze.py", "SIEVE vs LRU, crossovers"),
        ("make_slide_figures.py", "figures"), ("build_journey_deck.py", "this deck")]
for i, (a, b) in enumerate(pipe):
    x = 0.6 + i * 3.1
    label(s, x, 2.0, 2.6, 1.3, [a, b], fill=TEAL if i == 0 else LIGHT, color=WHITE if i == 0 else NAVY, size=16)
    if i < 3:
        arrow(s, x + 2.65, 2.65, x + 3.05, 2.65, color=TEAL)
cards = [("Resumable", "raw output is cached per (trace, algorithm); a crashed run continues where it stopped"),
         ("Comparable", "same simulator and traces as the authors, so results line up with the paper"),
         ("Reproducible", "results are in the repo, so figures rebuild on any OS without the simulator")]
for i, (h_, b) in enumerate(cards):
    x = 0.6 + i * 4.1
    shape(s, x, 3.85, 3.85, 2.85, LIGHT)
    circle(s, x + 0.3, 4.1, 0.55, "✓", fill=GREEN, size=16)
    text(s, x + 1.05, 4.15, 2.6, 0.45, h_, size=18, bold=True, font=HEAD)
    text(s, x + 0.3, 4.85, 3.3, 1.7, b, size=15, color=MID)
notes(s, "This is the pipeline and also a map of the v1 code. run_sweep.py runs all 720 simulations and writes "
      "one CSV. analyze.py compares SIEVE with LRU and finds crossover points. The figure script draws the "
      "graphs, and the deck script builds these slides. The sweep is resumable, comparable with the paper, "
      "and reproducible.")

# 13 MRC grid
s = content(1, "Extension 1  ·  Results", "Miss Ratio vs Cache Size, All Nine Traces")
pic(s, FIG1 / "slides/mrc_grid.png", 0.6, 1.75, 12.13, 4.0)
for i, (h_, b) in enumerate([("SIEVE (blue) is lowest or tied", "on most traces, clearest on Wikimedia"),
                             ("cluster50 is the exception", "SIEVE is clearly worse at small sizes"),
                             ("cluster10 is flat", "~50% misses at every size: eviction does not matter")]):
    label(s, 0.6 + i * 4.1, 5.95, 3.85, 0.85, [h_, b], fill=LIGHT, size=15)
notes(s, "Each panel is one trace: cache size on a log scale on the x-axis, miss ratio on the y-axis. All "
      "curves fall as the cache grows. SIEVE, in blue, is at the bottom or tied on most traces, most clearly on "
      "Wikimedia. But on cluster50 SIEVE is clearly worse at small sizes. cluster10 is flat at about 50 percent: "
      "about half of all requests are first requests for a new object, so no eviction choice helps.")

# 14 Scoreboard
s = content(1, "Extension 1  ·  Results", "SIEVE vs LRU: 91 Wins, 67 Ties, 22 Losses")
stat(s, 0.6, 1.9, 1.95, 1.45, "91", "SIEVE wins", color=GREEN)
stat(s, 2.7, 1.9, 1.95, 1.45, "67", "ties", color=GRAY)
stat(s, 4.8, 1.9, 1.95, 1.45, "22", "LRU wins", color=RED)
text(s, 0.6, 3.6, 6.15, 3.1, [
    "Out of 180 (trace, size) points, SIEVE wins or ties at **158 (88%)**.",
    "**Rise, hold, fade**: mixed below 0.05%, a steady win from 0.05–15% (median 2.5–3.5% fewer "
    "misses, Wikimedia up to 18%), and convergence above 20%.",
    "So the paper's claim mostly holds, but **not everywhere**.",
], size=16, bullets=True, space=10)
traces = ["cluster10", "cluster26", "cluster45", "cluster50", "cluster53", "meta_reag", "meta_rnha", "meta_rprn", "wiki_2019t"]
wins = [0, 1, 12, 7, 15, 10, 13, 14, 19]
ties = [20, 14, 8, 1, 0, 10, 7, 6, 1]
loss = [0, 5, 0, 12, 5, 0, 0, 0, 0]
bar_chart(s, 7.1, 1.75, 5.63, 5.0, traces, [("SIEVE wins", wins), ("tie", ties), ("LRU wins", loss)],
          stacked=True, colors=[GREEN, GRAY, RED], number_format='0;;;', legend=True, gap=40,
          axis_visible=False, label_size=12)
notes(s, "Here is the scoreboard. Out of 180 points, SIEVE wins 91, ties 67 and loses 22, so it wins or ties 88 "
      "percent of the time. The advantage has three regimes: mixed at the tiniest caches, a steady win in the "
      "middle, and convergence once almost everything fits. The chart on the right shows each trace's 20 points. "
      "All the red is on three traces.")

# 15 Where it loses
s = content(1, "Extension 1  ·  Results", "All 22 Losses Are on Three Twitter Traces")
pic(s, FIG1 / "slides/improvement.png", 0.6, 1.75, 7.3, 4.95)
for i, (t, n, d, col) in enumerate([("cluster50", "12 losses", "small caches: up to 24% more misses than LRU at 0.01%", RED),
                                    ("cluster26", "5 losses", "mostly ties, but 5 small, repeated losses", AMBER),
                                    ("cluster53", "5 losses", "the largest cache sizes (20–80%)", AMBER)]):
    y = 1.8 + i * 1.3
    shape(s, 8.25, y, 4.48, 1.15, LIGHT)
    text(s, 8.5, y + 0.12, 2.0, 0.4, t, size=18, bold=True, font=HEAD)
    text(s, 10.6, y + 0.14, 1.9, 0.4, n, size=15, bold=True, color=col, align=PP_ALIGN.RIGHT)
    text(s, 8.5, y + 0.55, 4.0, 0.55, d, size=14, color=MID)
label(s, 8.25, 5.75, 4.48, 0.95, "Every Meta and Wikimedia point: SIEVE wins or ties", fill=GREEN_L, size=15,
      bold=True)
notes(s, "Each line is one trace's improvement over LRU; above zero means SIEVE misses less. The losses are not "
      "spread out. cluster50 has 12, mostly at small caches, with up to 24 percent more misses than LRU. cluster26 "
      "and cluster53 have 5 each. On every CDN point SIEVE wins or ties. So the losses have a pattern, and a "
      "pattern can be explained.")

# 16 Bridge -> Extension 2
s = content(1, "Extension 1  ·  Takeaways", "What the Measurement Study Tells Us")
for i, (h_, b, col) in enumerate([
        ("The paper's claim mostly holds", "SIEVE wins or ties at 158 of 180 points; CDN traces never lose.", GREEN),
        ("There is a sweet spot", "0.05–15% of the working set: a steady 2.5–3.5% median gain.", TEAL),
        ("The losses have a pattern", "Three Twitter traces, specific sizes: cluster50 small, cluster53 large.", RED)]):
    y = 1.85 + i * 1.65
    circle(s, 0.6, y + 0.25, 0.7, str(i + 1), fill=col, size=20)
    text(s, 1.55, y + 0.15, 7.0, 0.45, h_, size=20, bold=True, font=HEAD)
    text(s, 1.55, y + 0.65, 7.0, 0.8, b, size=16, color=MID)
bridge_panel(s, "SIEVE is a good default, but it loses 22 times, always on the same kinds of traces.",
             "Why does SIEVE lose there, and can a small change fix it?", 2)
notes(s, "Three takeaways from Extension 1. The paper's claim mostly holds. There is a sweet spot of cache sizes "
      "where SIEVE wins steadily. And the losses have a clear pattern. That pattern is the starting point of "
      "Extension 2: why does SIEVE lose on these traces, and can we fix it without losing SIEVE's simplicity?")

# =====================================================================
# SECTION 3 - EXTENSION 2 : diagnose and fix
# =====================================================================

# 17 Ghost list
s = content(2, "Extension 2  ·  Diagnose and fix", "The Tool: a Ghost List of Evicted Keys")
text(s, 0.6, 1.8, 6, 0.35, "Cache (keys + values)", size=14, color=MID, bold=True)
for j, k in enumerate(["H", "G", "F", "E", "D"]):
    label(s, 0.6 + j * 0.95, 2.2, 0.8, 0.8, k, fill=TEAL, color=WHITE, size=18, bold=True)
arrow(s, 5.4, 2.6, 6.3, 2.6, color=RED)
text(s, 5.3, 2.15, 1.1, 0.3, "evict", size=12, color=RED, align=PP_ALIGN.CENTER)
text(s, 6.5, 1.8, 6, 0.35, "Ghost list (keys only, FIFO)", size=14, color=MID, bold=True)
for j, k in enumerate(["C", "B", "A"]):
    label(s, 6.5 + j * 0.95, 2.2, 0.8, 0.8, k, fill=WHITE, color=GRAY, size=18, bold=True, line=GRAY)
label(s, 0.6, 3.45, 5.9, 1.6, ["A miss on a key in the ghost list", "means we evicted it recently and it came back: "
                               "that eviction was a mistake."], fill=AMBER_L, size=17, align=PP_ALIGN.LEFT, margin=0.25)
label(s, 6.85, 3.45, 5.88, 1.6, ["Cheap", "stores no data, just a key (≈16 B) per entry"], fill=LIGHT, size=17,
      align=PP_ALIGN.LEFT, margin=0.25)
text(s, 0.6, 5.35, 12.1, 1.4, [
    "ARC and S3-FIFO use ghost lists; **plain SIEVE does not**.",
    "We first use one **only to measure** SIEVE's mistakes, then to fix them.",
], size=16, bullets=True)
notes(s, "To find out why SIEVE loses, we needed a way to see its mistakes. A ghost list is a FIFO of the keys of "
      "recently evicted objects. It stores no data, so it is cheap. If a request misses but its key is in the "
      "ghost list, we evicted that object recently and it came back, so that eviction was a mistake. ARC and "
      "S3-FIFO use this idea; SIEVE does not. We first added it only to measure.")

# 18 Diagnosis method
s = content(2, "Extension 2  ·  Diagnose and fix", "Diagnosis: Measuring SIEVE's Mistakes")
text(s, 0.6, 1.9, 5.6, 2.6, [
    "We instrumented SIEVE inside libCacheSim with a ghost list that **does not change any decision**.",
    "Check: all 171 miss ratios match the original sweep to 4 decimal places.",
    "For every miss: was the key in the ghost? Was the object ever hit while cached?",
], size=16, bullets=True, space=10)
rows = [["", "SIEVE wins", "SIEVE loses"],
        ["Misses on evicted objects that had been hit", "3.6%", "9.9%"],
        ["Misses on evicted objects never hit", "8.0%", "9.8%"],
        ["Evictions of never-hit objects", "76%", "39%"]]
table(s, 0.6, 4.6, 5.6, rows, col_w=[3.2, 1.2, 1.2], size=13, row_h=0.5, highlight={1: RED_L, 3: RED_L})
pic(s, FIG2 / "diag_ghost_misses.png", 6.6, 1.8, 6.13, 4.95)
notes(s, "We added the ghost list to SIEVE in a way that changes nothing: all 171 miss ratios match the original "
      "to four decimals. Then for every miss we recorded whether the key was in the ghost, and whether the object "
      "had ever been hit while cached. Where SIEVE loses, it evicts and re-fetches useful objects almost three "
      "times as often. The figure shows this tendency; it is not a perfect separation.")

# 19 Mode A
s = content(2, "Extension 2  ·  Diagnose and fix", "Failure Mode A: Demotion Too Quick")
for j, k in enumerate(["N", "F", "E", "D", "C"]):
    label(s, 0.6 + j * 1.05, 2.25, 0.85, 0.85, k, fill=AMBER if j == 0 else LIGHT,
          color=WHITE if j == 0 else NAVY, size=20, bold=True)
arrow(s, 1.02, 3.85, 1.02, 3.2, color=RED, width=3)
text(s, 0.4, 3.9, 1.3, 0.3, "hand", size=13, color=RED, bold=True, align=PP_ALIGN.CENTER)
text(s, 0.6, 1.85, 5.5, 0.35, "Tiny cache: the hand is right next to the new object N", size=14, color=MID)
text(s, 0.6, 4.45, 5.6, 2.3, [
    "A new object gets only as long as the hand takes to reach it, which can be **almost no time**.",
    "It is evicted before its second request arrives, then fetched again.",
    "Seen on **cluster50 at the smallest sizes**.",
], size=16, bullets=True, space=8)
stat(s, 6.7, 1.9, 2.9, 2.2, "87–92%", "of evictions are never-hit objects (at 0.01–0.02%)", color=RED,
     big_size=34)
stat(s, 9.83, 1.9, 2.9, 2.2, "18–21%", "of all misses are those objects coming straight back", color=RED,
     big_size=34)
label(s, 6.7, 4.4, 6.03, 2.3, ["What it needs", "new objects should get a full pass of protection, like LRU gives, "
                               "but only when the trace shows this pattern"], fill=TEAL_L, size=17,
      align=PP_ALIGN.LEFT, margin=0.3)
notes(s, "The first failure mode. In a tiny cache, the hand can be right next to a newly inserted object. SIEVE "
      "gives a new object only as long as the hand takes to reach it, and here that is almost nothing. So the "
      "object is evicted before its second request arrives. On cluster50 at the smallest sizes, about 90 percent "
      "of evictions are objects never hit, and a fifth of all misses are those objects coming right back.")

# 20 Mode B
s = content(2, "Extension 2  ·  Diagnose and fix", "Failure Mode B: Memory Too Short")
text(s, 0.6, 1.85, 7, 0.35, "One object with steady but spaced-out reuse", size=14, color=MID)
line(s, 0.6, 2.95, 7.9, 2.95, color=NAVY, width=2)
for x, lab in [(0.9, "req"), (3.0, "req"), (5.1, "req"), (7.2, "req")]:
    circle(s, x, 2.75, 0.4, "", fill=TEAL)
    text(s, x - 0.2, 2.25, 0.8, 0.3, lab, size=12, color=TEAL, align=PP_ALIGN.CENTER)
for x in (2.0, 4.1, 6.2):
    label(s, x - 0.35, 3.25, 0.9, 0.42, "pass", fill=AMBER_L, color=AMBER, size=12, bold=True, radius=0.5)
label(s, 4.2, 3.85, 3.7, 0.55, "visited bit cleared → evicted → re-fetched", fill=RED_L, color=RED, size=13,
      bold=True, radius=0.5)
text(s, 0.6, 4.7, 7.3, 2.0, [
    "SIEVE has **one bit**: a useful object is protected for only **one pass** of the hand.",
    "If its next request comes after that pass, it is evicted and fetched again.",
    "Seen on **cluster50 at 2–20%, cluster26, cluster53 at 20–80%**.",
], size=16, bullets=True, space=8)
stat(s, 8.5, 1.9, 4.23, 2.2, "up to 38%", "of misses at these points are such re-fetches", color=RED, big_size=40)
label(s, 8.5, 4.4, 4.23, 2.3, ["What it needs", "remember objects that already proved useful, even after "
                               "they are evicted"], fill=TEAL_L, size=17, align=PP_ALIGN.LEFT, margin=0.3)
notes(s, "The second failure mode. SIEVE has a single bit, so an object that was useful is protected for just "
      "one pass of the hand. An object that is reused steadily but with long gaps gets its bit cleared, then "
      "evicted, then fetched again. At these points up to 38 percent of misses are exactly this. The fix needs "
      "memory beyond the cache: remember objects that already proved useful.")

# 21 SIEVE-AD design
s = content(2, "Extension 2  ·  Diagnose and fix", "SIEVE-AD: One Rule per Failure Mode")
label(s, 0.6, 1.9, 5.9, 2.35, ["Rule 1: ghost re-entry  (fixes Mode B)",
                               "A missing object found in the ghost list is inserted with visited = 1, "
                               "so the hand skips it once. It has proven it gets reused."],
      fill=TEAL_L, size=17, align=PP_ALIGN.LEFT, margin=0.3)
label(s, 6.83, 1.9, 5.9, 2.35, ["Rule 2: adaptive protection  (fixes Mode A)",
                                "Every 4 × cache-size requests, measure ghost hits on never-hit objects. "
                                "Above 10%: protect all new objects. Below 5%: back to SIEVE."],
      fill=AMBER_L, size=17, align=PP_ALIGN.LEFT, margin=0.3)
text(s, 0.6, 4.55, 6.0, 0.4, "Everything else stays SIEVE", size=19, bold=True, font=HEAD)
text(s, 0.6, 5.05, 6.0, 1.7, ["one FIFO queue, one hand, one visited bit",
                              "nothing moves on a hit, no lock on a hit",
                              "cost: a ghost FIFO of keys + two counters"], size=16, bullets=True)
shape(s, 6.83, 4.55, 5.9, 2.15, NAVY)
text(s, 7.13, 4.7, 5.3, 0.35, "WHY 10% AND 5%?", size=12, color=ICE, bold=True)
text(s, 7.13, 5.1, 5.3, 1.5, "The gap is **hysteresis**: the rule switches on at 10% and off at 5%, so it does not "
     "flip back and forth on noise.", size=16, color=WHITE)
notes(s, "SIEVE-AD adds one rule for each failure mode. Rule one fixes mode B: if a missing object is in the "
      "ghost list, it comes back with its visited bit already set, so it survives one more pass. Rule two fixes "
      "mode A: every window of four times the cache size, we measure how often never-hit objects come back. "
      "Above 10 percent, new objects are protected; below 5 percent, back to plain SIEVE. Everything else is "
      "unchanged, so hits still take no lock.")

# 22 Implementation
s = content(2, "Extension 2  ·  Diagnose and fix", "Implementation inside libCacheSim")
code(s, 0.6, 1.85, 6.6, 4.85,
     "on miss(x):\n"
     "    evict with the SIEVE hand      # unchanged\n"
     "    if x in ghost:                 # Rule 1\n"
     "        insert x, visited = 1\n"
     "    elif protect_new:              # Rule 2\n"
     "        insert x, visited = 1\n"
     "    else:\n"
     "        insert x, visited = 0\n"
     "\n"
     "every 4 x C requests:\n"
     "    r = ghost hits on never-hit / requests\n"
     "    if r > 10%: protect_new = True\n"
     "    if r <  5%: protect_new = False", size=14)
rows = [["mode", "cachesim name", "what it is"], ["0", "sieve-ad mode=0", "SIEVE + ghost, measurement only"],
        ["1", "SIEVE-G", "Rule 1 only"], ["2", "SIEVE-AD", "Rule 1 + Rule 2"]]
table(s, 7.6, 1.85, 5.13, rows, col_w=[0.8, 1.8, 2.53], size=14, row_h=0.5)
stat(s, 7.6, 4.15, 2.45, 1.4, "~300", "lines of C (SieveAdaptive.c)", big_size=32)
stat(s, 10.28, 4.15, 2.45, 1.4, "0", "list operations on a hit", big_size=32)
text(s, 7.6, 5.8, 5.13, 0.9, "Registered as a new algorithm in cachesim, so it runs on the same 180 points as "
     "every other policy.", size=14, color=MID)
notes(s, "This is SIEVE-AD in pseudocode. The eviction itself is SIEVE's hand, unchanged. Only the insert "
      "differs: visited is set to 1 if the key was in the ghost list, or if the adaptive rule says new objects "
      "need protection. It is about 300 lines of C in SieveAdaptive.c, registered in cachesim with three modes: "
      "mode 0 for measurement, mode 1 with only the ghost rule, which we call SIEVE-G, and mode 2, full SIEVE-AD.")

# 23 Results
s = content(2, "Extension 2  ·  Results", "SIEVE-AD Closes 71.5% of the Gap to LRU")
pic(s, FIG2 / "eval_losing_traces.png", 0.6, 1.75, 12.13, 3.4)
stat(s, 0.6, 5.3, 2.85, 1.45, "71.5%", "of SIEVE's gap to LRU closed at the 22 losing points")
stat(s, 3.7, 5.3, 2.85, 1.45, "22 → 13", "losses against LRU", color=GREEN)
stat(s, 6.8, 5.3, 2.85, 1.45, "+0.60%", "mean miss reduction vs SIEVE, all 180 points")
stat(s, 9.88, 5.3, 2.85, 1.45, "108", "wins vs LRU (SIEVE: 91)", color=GREEN)
notes(s, "On the 22 points where SIEVE lost, SIEVE-AD closes 71.5 percent of the gap to LRU. Losses against LRU "
      "drop from 22 to 13, and wins go from 91 to 108. Across all 180 points it is 0.6 percent better than SIEVE "
      "on average, so the fix does not hurt where SIEVE was already good.")

# 24 Bridge -> Cost
s = content(2, "Extension 2  ·  Takeaways", "How SIEVE-AD Compares, Honestly")
bar_chart(s, 0.6, 1.75, 8.1, 3.4, ["SIEVE", "SIEVE-AD", "ARC", "S3-FIFO"],
          [("wins vs LRU", [91, 108, 94, 111]), ("ties", [67, 59, 73, 58]), ("losses", [22, 13, 13, 11])],
          stacked=True, colors=[GREEN, GRAY, RED], number_format='0', legend=True, gap=45,
          axis_visible=False, label_size=13)
text(s, 0.6, 5.3, 8.1, 1.45, [
    "**S3-FIFO is still better on average**; SIEVE-AD keeps SIEVE's single queue and lock-free hits.",
    "Honest regression: **cluster26 at 0.05%** is slightly worse than SIEVE.",
], size=15, bullets=True, space=6)
bridge_panel(s, "SIEVE-AD fixes most of SIEVE's losses with two small rules.",
             "But it adds a ghost list. What does that cost in memory?", 3)
notes(s, "Against LRU, SIEVE-AD goes from 91 to 108 wins and from 22 to 13 losses, on par with ARC. S3-FIFO is "
      "still better on average, and we say so. SIEVE-AD's advantage is that it keeps SIEVE's simple structure. "
      "There is one small regression, cluster26 at 0.05 percent. And SIEVE-AD adds a ghost list. Our TA asked "
      "exactly the right question: does that double the storage?")

# =====================================================================
# SECTION 4 - COST
# =====================================================================

# 25 TA objection
s = content(3, "Is the fix worth it?", "The Objection: “The Ghost List Doubles Storage”")
shape(s, 0.6, 1.9, 7.4, 2.6, NAVY)
text(s, 0.95, 2.05, 6.8, 0.8, "“", size=60, color=AMBER, font=HEAD, bold=True)
text(s, 0.95, 2.75, 6.8, 1.5, "Show real-world usefulness and the cost: the ghost list doubles storage.",
     size=22, color=WHITE, font=HEAD)
text(s, 0.95, 4.0, 6.8, 0.35, "TA feedback, 19 Nov 2026", size=13, color=ICE)
text(s, 0.6, 4.85, 7.4, 1.9, [
    "A fair point: the ghost has as many entries as the cache.",
    "But entries are not the same size, so we **measured** the cost in bytes.",
    "And we asked the fair question: does SIEVE-AD win **at equal memory**?",
], size=16, bullets=True, space=8)
label(s, 8.4, 1.9, 4.33, 1.45, ["Cached object", "value + key + list pointers + hash slot"], fill=LIGHT, size=17)
label(s, 8.4, 3.55, 4.33, 1.45, ["Ghost entry", "key + hash slot only, no value"], fill=TEAL_L, size=17)
label(s, 8.4, 5.2, 4.33, 1.5, ["Three experiments", "cost in bytes · smaller ghost · equal memory"],
      fill=AMBER_L, size=17)
notes(s, "Our TA's feedback was to show real-world usefulness and the cost, because the ghost list seems to "
      "double the storage. It does have as many entries as the cache. But a ghost entry holds only a key, not the "
      "value. So we measured the cost in bytes, tried smaller ghosts, and compared at equal memory. The next "
      "four slides are those answers.")

# 26 Memory model
s = content(3, "Is the fix worth it?", "The Memory Model: What Each Entry Costs")
rows = [["Entry", "Bytes", "Made of"], ["Cached object", "mean size + 32", "8 key + 16 list prev/next + 8 hash slot"],
        ["Ghost entry", "16", "8 key in a ring buffer + 8 hash slot"],
        ["Ghost entry (pessimistic)", "32", "used as a stress case"]]
table(s, 0.6, 1.9, 7.4, rows, col_w=[2.4, 1.6, 3.4], size=14, row_h=0.55)
text(s, 0.6, 4.4, 7.4, 2.3, [
    "Ghost cost relative to the cache depends on **object size**.",
    "A 23 KB Wikimedia object vs a 16 B ghost key: the ghost is ~0.07% of the cache.",
    "A 22 B Twitter value vs a 16 B ghost key: the ghost is a real fraction.",
], size=16, bullets=True, space=8)
text(s, 8.4, 1.85, 4.3, 0.35, "Bytes per entry (Wikimedia)", size=14, bold=True, color=MID)
shape(s, 8.4, 2.3, 4.33, 0.6, TEAL)
text(s, 8.55, 2.35, 4, 0.5, "cached object  ≈ 23,000 B", size=14, color=WHITE, bold=True, anchor=MSO_ANCHOR.MIDDLE)
shape(s, 8.4, 3.0, 0.08, 0.6, AMBER)
text(s, 8.6, 3.05, 4, 0.5, "ghost entry  16 B", size=14, color=AMBER, bold=True, anchor=MSO_ANCHOR.MIDDLE)
text(s, 8.4, 4.0, 4.3, 0.35, "Bytes per entry (Twitter cluster10)", size=14, bold=True, color=MID)
shape(s, 8.4, 4.45, 4.33 * 54 / 70, 0.6, TEAL)
text(s, 8.55, 4.5, 3.2, 0.5, "cached  54 B", size=14, color=WHITE, bold=True, anchor=MSO_ANCHOR.MIDDLE)
shape(s, 8.4, 5.15, 4.33 * 16 / 70, 0.6, AMBER)
text(s, 9.5, 5.2, 3.0, 0.5, "ghost  16 B", size=14, color=AMBER, bold=True, anchor=MSO_ANCHOR.MIDDLE)
text(s, 8.4, 6.0, 4.33, 0.7, "Bars to scale within each trace.", size=12, color=GRAY)
notes(s, "This is the memory model. A cached object costs its value plus 32 bytes of key, list pointers and hash "
      "slot. A ghost entry costs 16 bytes: a key and a hash slot. We also test 32 bytes as a pessimistic case. "
      "So the cost depends on object size. Against a 23 kilobyte Wikimedia object, 16 bytes is nothing. Against "
      "a 22 byte Twitter value, it is a real fraction.")

# 27 Ghost memory by trace
s = content(3, "Is the fix worth it?", "Ghost Memory by Trace: Never Double")
bar_chart(s, 0.6, 1.75, 7.6, 4.6, ["cluster10", "cluster45", "cluster26", "cluster53", "cluster50", "wiki_2019t", "meta (CDN)"],
          [("ghost as % of cache memory", [29.6, 21.2, 10.0, 1.1, 0.10, 0.07, 0.0])],
          point_colors={0: RED, 1: RED, 2: AMBER}, number_format='0.0#"%"', gap=45, axis_visible=False,
          label_size=13, max_v=36)
text(s, 0.6, 6.4, 7.6, 0.3, "Ghost at its original size (1.0 × cache entries), 16 B per entry.", size=11, color=GRAY)
stat(s, 8.6, 1.9, 4.13, 1.6, "10–30%", "extra memory on tiny-object traces (cluster10/45/26)", color=RED)
stat(s, 8.6, 3.7, 4.13, 1.6, "≈1%", "or less on everything else, ~0% on CDNs", color=GREEN)
label(s, 8.6, 5.5, 4.13, 1.2, "The TA is partly right: it is never double, but it matters for small KV objects",
      fill=NAVY, color=WHITE, size=15, bold=True)
notes(s, "Here is the ghost's memory as a share of cache memory, at its original size. On Twitter cluster10, with "
      "22 byte objects, it is about 30 percent. On cluster45 about 21 and on cluster26 about 10 percent. On every "
      "other trace it is around one percent or less, and on Meta CDN essentially zero. So the TA is partly right. "
      "It never doubles storage, but for tiny key-value objects it is a real cost.")

# 28 Ghost size
s = content(3, "Is the fix worth it?", "Half the Ghost Keeps ~97% of the Benefit")
bar_chart(s, 0.6, 1.75, 7.6, 4.6, ["0.05×", "0.1×", "0.25×", "0.5×", "1.0×"],
          [("gap to LRU closed (%)", [34.0, 44.6, 57.0, 69.2, 71.5])], horizontal=False,
          point_colors={3: TEAL, 0: GRAY, 1: GRAY, 2: GRAY, 4: GRAY}, number_format='0.0"%"', gap=55,
          axis_visible=False, label_size=13, max_v=85)
text(s, 0.6, 6.4, 7.6, 0.35, "Ghost size as a multiple of the cache's entry count; gap closed at the 22 losing points.",
     size=12, color=GRAY)
stat(s, 8.6, 1.9, 4.13, 1.7, "69.2%", "gap closed with a ghost half the size (vs 71.5% at full size)")
stat(s, 8.6, 3.8, 4.13, 1.7, "½", "the memory cost, for ~97% of the benefit", color=AMBER)
label(s, 8.6, 5.7, 4.13, 1.0, "Default from here on: ghost = 0.5 × cache", fill=TEAL_L, size=16, bold=True)
notes(s, "Next we shrank the ghost. With a ghost half the cache's entry count, SIEVE-AD still closes 69 percent of "
      "the gap, against 71.5 at full size. That is about 97 percent of the benefit for half the memory. Below "
      "a quarter, the gain drops off, because a shorter ghost remembers fewer mistakes. So from here on, our "
      "default is a ghost of 0.5 times the cache.")

# 29 Bridge -> Go cache
s = content(3, "Is the fix worth it?", "The Fair Test: SIEVE-AD vs LRU at Equal Memory")
rows = [["Case (LRU gets the ghost's bytes as extra cache)", "W / T / L", "Mean"],
        ["Ghost 0.5×, 16 B entries", "94 / 70 / 16", "+2.61%"],
        ["Ghost 0.5×, 32 B entries", "92 / 70 / 18", "+2.45%"],
        ["Ghost 1.0×, 32 B entries", "89 / 69 / 22", "+1.99%"]]
table(s, 0.6, 1.9, 8.0, rows, col_w=[4.6, 1.8, 1.6], size=14, row_h=0.55, highlight={1: GREEN_L})
text(s, 0.6, 4.3, 8.0, 2.4, [
    "LRU is given SIEVE-AD's ghost memory as extra cache space, so any win comes from **better decisions**.",
    "With ghost 0.5×, SIEVE-AD still wins **94** points and loses only **16**.",
    "A full-size, 32 B ghost is too expensive on tiny objects: stick with 0.25–0.5×.",
], size=15, bullets=True, space=8)
bridge_panel(s, "At equal memory, SIEVE-AD still beats LRU: +2.6% fewer misses on average.",
             "A simulator is not a server. Is it fast under real concurrency?", 4)
notes(s, "This is the fair test. We give LRU the ghost's memory as extra cache space and compare again. With the "
      "half-size ghost and 16 byte entries, SIEVE-AD wins 94 points, ties 70 and loses 16, with 2.6 percent fewer "
      "misses on average. A full-size ghost with 32 byte entries is too expensive on tiny objects. So the fix is "
      "worth its memory. But so far everything is in a single-threaded simulator.")

# =====================================================================
# SECTION 5 - GO CONCURRENT CACHE
# =====================================================================

# 30 Why LRU scales badly
s = content(4, "From simulator to real code", "Why LRU Scales Badly: a Lock on Every Hit")
text(s, 0.6, 1.85, 5.8, 0.35, "LRU: every hit moves a node in one shared list", size=15, bold=True, color=RED)
for i in range(4):
    label(s, 0.6, 2.35 + i * 0.62, 1.4, 0.48, f"thread {i + 1}", fill=LIGHT, size=13)
    arrow(s, 2.05, 2.59 + i * 0.62, 3.0, 3.3, color=RED, width=1.5)
label(s, 3.05, 2.85, 1.2, 0.9, "lock", fill=RED, color=WHITE, size=16, bold=True)
arrow(s, 4.3, 3.3, 4.9, 3.3, color=RED)
label(s, 4.95, 2.85, 1.4, 0.9, "list", fill=RED_L, size=16, bold=True)
text(s, 6.9, 1.85, 5.8, 0.35, "SIEVE: a hit only sets a bit", size=15, bold=True, color=GREEN)
for i in range(4):
    label(s, 6.9, 2.35 + i * 0.62, 1.4, 0.48, f"thread {i + 1}", fill=LIGHT, size=13)
    arrow(s, 8.35, 2.59 + i * 0.62, 9.3, 2.59 + i * 0.62, color=GREEN, width=1.5)
    label(s, 9.35, 2.35 + i * 0.62, 1.7, 0.48, "visited = 1", fill=GREEN_L, size=13)
rows = [["", "Work on a hit", "Lock on a hit?"], ["LRU", "move object to the list front", "yes, global"],
        ["SIEVE", "set the visited bit", "no"], ["SIEVE-AD", "same, + a sampled request count", "no"]]
table(s, 0.6, 5.0, 12.13, rows, col_w=[2.0, 6.5, 3.63], size=14, row_h=0.42)
notes(s, "Most requests are hits, so the hit path decides throughput. In LRU every hit moves a node in a shared "
      "list, so every thread has to take the same lock, and they queue up. In SIEVE a hit just sets a bit, so "
      "threads do not block each other. SIEVE-AD keeps that property. On a miss, every design takes a lock. "
      "The question is whether this advantage survives in real code.")

# 31 Go design
s = content(4, "From simulator to real code", "Our Go Cache: Built So Hits Never Lock")
cards = [("Lock-free index", "hash table lookups take no lock; only the lock holder changes it, readers use atomic pointers"),
         ("Quiet hit path", "the visited bit is written only when it changes, so hot objects are only read"),
         ("Sampled counter", "SIEVE-AD counts 1 in 64 requests, so no counter is written by every thread"),
         ("Allocation-free ghost", "fixed slab + purpose-built hash table; nothing allocated inside the lock"),
         ("16-way sharding", "X-sh16 splits any cache into 16 pieces by key hash, applied to every policy"),
         ("Same algorithm", "same hand, ghost, window and thresholds as SieveAdaptive.c")]
for i, (h_, b) in enumerate(cards):
    x = 0.6 + (i % 3) * 4.1
    y = 1.9 + (i // 3) * 2.45
    shape(s, x, y, 3.85, 2.2, LIGHT)
    circle(s, x + 0.25, y + 0.25, 0.5, str(i + 1), fill=TEAL, size=15)
    text(s, x + 0.9, y + 0.3, 2.8, 0.45, h_, size=17, bold=True, font=HEAD)
    text(s, x + 0.25, y + 0.9, 3.4, 1.25, b, size=14, color=MID)
notes(s, "We wrote LRU, SIEVE and SIEVE-AD in Go as thread-safe caches. The index can be read without a lock. A "
      "hit writes the visited bit only if it changes. SIEVE-AD's adaptive rule counts requests by sampling, one in "
      "64, so there is no shared counter every thread writes. The ghost list allocates nothing inside the lock. "
      "And we shard every policy 16 ways, which is how production caches scale, so the comparison is fair.")

# 32 Validation
s = content(4, "From simulator to real code", "Validation: Go Matches libCacheSim, 32 of 32")
rows = [["Trace", "Cache size", "LRU", "SIEVE", "SIEVE-G", "SIEVE-AD"],
        ["cluster50", "26", "0.7417", "0.9230", "0.8527", "0.7984"],
        ["cluster50", "2,654", "0.5683", "0.5471", "0.5379", "0.5383"],
        ["cluster50", "26,549", "0.1828", "0.1875", "0.1829", "0.1829"],
        ["cluster53", "72", "0.6908", "0.6356", "0.6313", "0.6313"],
        ["cluster53", "726", "0.4452", "0.3598", "0.3553", "0.3553"],
        ["cluster53", "72,644", "0.0531", "0.0523", "0.0522", "0.0522"]]
table(s, 0.6, 1.9, 7.9, rows, col_w=[1.5, 1.4, 1.25, 1.25, 1.25, 1.25], size=14, row_h=0.5)
text(s, 0.6, 5.55, 7.9, 1.0, "Miss ratios from the Go cache (6 of the 32 cases shown). Every one equals "
     "libCacheSim's to 4 decimals.", size=13, color=GRAY)
stat(s, 8.9, 1.9, 3.83, 1.9, "32 / 32", "cases identical to the simulator", color=GREEN, big_size=40)
label(s, 8.9, 4.05, 3.83, 2.6, ["Why it matters", "any speed difference we measure next is the same algorithm, "
                                "not a different one"], fill=TEAL_L, size=16, align=PP_ALIGN.LEFT, margin=0.25)
notes(s, "Before measuring speed, we checked correctness. On two traces, four policies and four sizes, the Go "
      "cache gives exactly the same miss ratio as libCacheSim, 32 out of 32. That matters because it means any "
      "speed difference we measure next is the same algorithm, just in real concurrent code.")

# 33 Throughput
s = content(4, "From simulator to real code", "3.5× LRU's Throughput, 11× Lower Tail Latency")
bar_chart(s, 0.6, 1.75, 7.6, 4.6, ["LRU", "SIEVE", "SIEVE-AD", "LRU-sh16", "SIEVE-sh16", "SIEVE-AD-sh16"],
          [("Mops/s at 16 threads", [3.4, 12.5, 6.5, 10.8, 38.1, 28.4])], horizontal=True,
          point_colors={0: GRAY, 3: GRAY, 1: BLUE, 4: BLUE, 2: TEAL, 5: TEAL}, number_format='0.0', gap=40,
          axis_visible=False, label_size=13, max_v=45)
text(s, 0.6, 6.4, 7.6, 0.35, "Twitter cluster53, cache 10%, 16 threads, median of 5 runs (Mops/s).", size=12, color=GRAY)
stat(s, 8.6, 1.9, 1.98, 1.55, "38.1", "SIEVE-sh16 Mops/s", color=BLUE, big_size=30)
stat(s, 10.75, 1.9, 1.98, 1.55, "10.8", "LRU-sh16 Mops/s", color=GRAY, big_size=30)
stat(s, 8.6, 3.6, 1.98, 1.55, "1.8 µs", "SIEVE-sh16 p99", color=BLUE, big_size=26)
stat(s, 10.75, 3.6, 1.98, 1.55, "19.8 µs", "LRU-sh16 p99", color=GRAY, big_size=26)
label(s, 8.6, 5.35, 4.13, 1.35, ["SIEVE-AD-sh16: 28.4 Mops/s", "2.6× sharded LRU, and 62% less CPU per request"],
      fill=TEAL_L, size=16)
notes(s, "On cluster53 at 16 threads, sharded SIEVE does 38 million operations per second against 10.8 for "
      "sharded LRU: 3.5 times. Its 99th percentile latency is 1.8 microseconds against 19.8. SIEVE-AD sharded does "
      "28.4 million, 2.6 times LRU, and uses 62 percent less CPU per request. Unsharded LRU actually gets slower "
      "as threads are added.")

# 34 Bridge -> Real world
s = content(4, "From simulator to real code", "What Concurrency Taught Us, Including the Limits")
for i, (h_, b, col) in enumerate([
        ("Unsharded caches do not scale", "even SIEVE: every miss still takes the one insert lock", AMBER),
        ("Little gain when most requests miss", "the hit path is SIEVE's advantage; misses all lock", AMBER),
        ("SIEVE-AD costs throughput vs SIEVE", "0.5–0.75× SIEVE (ghost lookups on misses), still 1.5–2.6× LRU", RED)]):
    y = 1.85 + i * 1.65
    circle(s, 0.6, y + 0.25, 0.7, "!", fill=col, size=20)
    text(s, 1.55, y + 0.15, 7.0, 0.45, h_, size=19, bold=True, font=HEAD)
    text(s, 1.55, y + 0.65, 7.0, 0.8, b, size=16, color=MID)
bridge_panel(s, "SIEVE-AD is correct in real code and much faster than LRU when sharded.",
             "It is fast. Does it actually reduce load on a real service?", 5)
notes(s, "We also found limits. Without sharding, nothing scales, because every miss takes the insert lock. When "
      "most requests miss, there is little gain, because SIEVE's advantage is on hits. And SIEVE-AD is slower "
      "than plain SIEVE, about half to three quarters, but still well ahead of LRU. Fast is good, but the real "
      "question for a provider is backend load.")

# =====================================================================
# SECTION 6 - REAL WORLD
# =====================================================================

# 35 Proxy architecture
s = content(5, "Real-world usefulness", "The Demo: a Real HTTP Caching Proxy")
label(s, 0.6, 2.1, 2.7, 1.5, ["loadgen", "real traces, 10K req/s, open loop"], fill=LIGHT, size=17)
label(s, 4.3, 1.9, 4.0, 1.9, ["caching proxy", "our Go cache, 16 shards, request coalescing"], fill=TEAL,
      color=WHITE, size=18)
label(s, 9.3, 2.1, 3.43, 1.5, ["origin", "2 ms per fetch"], fill=LIGHT, size=17)
arrow(s, 3.35, 2.85, 4.25, 2.85, color=NAVY)
arrow(s, 8.35, 2.85, 9.25, 2.85, color=RED, dash=True)
text(s, 8.2, 2.4, 1.2, 0.3, "misses", size=12, color=RED, align=PP_ALIGN.CENTER)
rows = [["Scenario", "Trace", "Cache"], ["Web CDN", "Wikimedia", "40K objects"],
        ["Key-value (small cache)", "Twitter cluster53", "1%"], ["Key-value (larger cache)", "Twitter cluster50", "5%"]]
table(s, 0.6, 4.2, 6.6, rows, col_w=[2.6, 2.4, 1.6], size=14, row_h=0.5)
text(s, 7.6, 4.2, 5.13, 2.5, [
    "Measured: **origin requests**, origin bytes, latency, heap.",
    "56 runs (3–5 per configuration), 0 errors.",
    "LRU vs SIEVE vs SIEVE-AD (ghost 0.5× and 1.0×).",
], size=16, bullets=True, space=8)
notes(s, "To test real-world usefulness, we built an HTTP caching proxy around our Go cache, in front of an "
      "origin server that takes 2 milliseconds per fetch. A load generator replays real traces at 10 thousand "
      "requests per second, open loop, which means it does not slow down when the server does. We ran three "
      "scenarios, a web CDN and two key-value caches, and measured how many requests reach the origin.")

# 36 Demo results
s = content(5, "Real-world usefulness", "Fewer Requests Reach the Origin")
bar_chart(s, 0.6, 1.75, 7.6, 4.6, ["Wikimedia 40K", "cluster53 1%", "cluster50 5%"],
          [("SIEVE", [9.4, 4.8, -4.7]), ("SIEVE-AD (ghost 0.5×)", [10.9, 6.3, -0.5])], horizontal=False,
          colors=[BLUE, TEAL], number_format='+0.0"%";-0.0"%"', legend=True, gap=80, axis_visible=False,
          label_size=13, max_v=13, min_v=-7)
text(s, 0.6, 6.4, 7.6, 0.35, "Origin requests saved vs LRU (higher is better); cluster50 at 5% is a tie. Medians of 3–5 runs.",
     size=12, color=GRAY)
stat(s, 8.6, 1.9, 4.13, 1.55, "−10.9%", "origin requests on Wikimedia", color=GREEN)
stat(s, 8.6, 3.6, 4.13, 1.55, "−16.7%", "origin bytes on Wikimedia (23.3 → 19.4 GB)", color=GREEN)
stat(s, 8.6, 5.3, 1.98, 1.4, "−3.9%", "median latency", color=GREEN, big_size=26)
stat(s, 10.75, 5.3, 1.98, 1.4, "+14%", "proxy memory (heap)", color=AMBER, big_size=26)
notes(s, "With real traffic through a real proxy, SIEVE-AD cuts origin requests by 10.9 percent on Wikimedia and "
      "origin bytes by 16.7 percent. On cluster53 with a 1 percent cache it saves 6.3 percent. On cluster50 at 5 "
      "percent plain SIEVE is worse than LRU, and SIEVE-AD brings it back to a tie. The proxy numbers match the "
      "simulator to three digits. The cost: median latency is 3.9 percent lower, and the proxy uses about 14 percent "
      "more memory.")

# 37 Touch-waiters
s = content(5, "Real-world usefulness", "What the Demo Taught Us: Coalesced Requests")
label(s, 0.6, 1.95, 2.0, 0.8, "request 1", fill=TEAL, color=WHITE, size=15, bold=True)
for i in range(3):
    label(s, 0.6, 2.95 + i * 0.6, 2.0, 0.45, f"request {i + 2} (waits)", fill=LIGHT, size=13)
arrow(s, 2.65, 2.35, 3.95, 2.35, color=NAVY)
label(s, 4.0, 1.95, 2.3, 0.8, "fetch from origin", fill=AMBER_L, size=14, bold=True)
text(s, 0.6, 4.85, 5.8, 1.9, [
    "Waiting requests share one fetch and **never call the cache**.",
    "So SIEVE never sets the visited bit for an object requested several times, and evicts it as unpopular.",
    "LRU is unaffected: an insert already puts the object at the head.",
], size=15, bullets=True, space=6)
stat(s, 6.9, 1.9, 2.8, 1.7, "39%", "SIEVE origin fetches in the proxy (cluster50)", color=RED, big_size=36)
stat(s, 9.93, 1.9, 2.8, 1.7, "30.5%", "SIEVE in the simulator", color=TEAL, big_size=36)
label(s, 6.9, 3.85, 5.83, 1.35, ["Fix: one line, -touch-waiters", "after a coalesced fetch, call Get(key) once so the "
                                 "cache sees the hit"], fill=GREEN_L, size=16, align=PP_ALIGN.LEFT, margin=0.25)
label(s, 6.9, 5.4, 5.83, 1.3, ["With the fix", "the proxy matches the simulator to 3 digits in every scenario"],
      fill=NAVY, color=WHITE, size=16, align=PP_ALIGN.LEFT, margin=0.25)
notes(s, "The demo taught us something a simulator cannot. Real proxies coalesce requests: while one request "
      "fetches a missing object, others for the same key wait and share the result. Those waiting requests never "
      "touch the cache, so SIEVE never sets the visited bit and evicts the object as unpopular. In the proxy, "
      "SIEVE fetched 39 percent from origin against 30.5 offline. The fix is one line: after a shared fetch, call "
      "Get once. Any CDN integrating SIEVE needs this.")

# 38 Byte-limited
s = content(5, "Real-world usefulness", "Byte-Limited Caches: How CDNs Really Size Caches")
pic(s, FIG3 / "bytes_vs_lru.png", 0.6, 1.75, 12.13, 2.75)
rows = [["SIEVE-AD vs LRU at equal memory", "Backend requests", "Backend bytes"],
        ["Wikimedia CDN", "+11.6%  (10 / 0 / 0)", "+14.9%  (10 / 0 / 0)"],
        ["Meta CDN", "−1.2%  (0 / 16 / 14)", "−0.3%  (0 / 27 / 3)"],
        ["Twitter", "+2.9%  (27 / 19 / 4)", "+2.2%  (23 / 20 / 7)"]]
table(s, 0.6, 4.7, 8.0, rows, col_w=[3.2, 2.4, 2.4], size=14, row_h=0.5, highlight={1: GREEN_L})
label(s, 8.95, 4.7, 3.78, 2.0, ["Meta: a tie on bandwidth", "plain SIEVE loses 1.9% there too; SIEVE-AD recovers part of it"],
      fill=LIGHT, size=15)
notes(s, "Real web caches are limited by bytes, not object count, so we reran with real object sizes. On "
      "Wikimedia, SIEVE-AD beats LRU at all 10 sizes: 11.6 percent fewer backend requests and 14.9 percent fewer "
      "bytes. On Meta CDN, any SIEVE-family policy is slightly worse than LRU on requests, and on bytes, which "
      "is what a CDN pays for, it is a tie. Twitter gains 2.9 percent.")

# 39 Drop-in
s = content(5, "Real-world usefulness", "Adoption Is a One-Line Change")
code(s, 0.6, 1.85, 7.0, 2.6,
     '- import "github.com/golang/groupcache/lru"\n'
     '+ import "sievecache/dropin/lru"\n'
     "\n"
     "c := lru.New(100000)   // same API\n"
     "c.Add(key, value)\n"
     "v, ok := c.Get(key)", size=15)
text(s, 0.6, 4.7, 7.0, 2.0, [
    "**Same API** as groupcache's lru: New, Add, Get, Remove, RemoveOldest, Len, Clear, OnEvicted.",
    "groupcache's own LRU tests pass unchanged; a 3M-request replay matches the simulator.",
    "One knob, GhostRatio (default 0.5); rollback = change the import back.",
], size=15, bullets=True, space=6)
stat(s, 8.0, 1.9, 2.25, 1.55, "166", "lines of Go", big_size=34)
stat(s, 10.48, 1.9, 2.25, 1.55, "−62%", "CPU vs sharded LRU", big_size=30, color=GREEN)
shape(s, 8.0, 3.65, 4.73, 3.05, LIGHT)
text(s, 8.25, 3.8, 4.3, 0.35, "PER 1 BILLION REQUESTS", size=12, color=TEAL, bold=True)
text(s, 8.25, 4.2, 4.3, 2.4, [
    "Wikimedia, 1% cache: **81.9 M** fewer backend requests, **~2.7 TB** less origin traffic",
    "Twitter cluster53, 1%: **10.3 M** fewer requests, ~72 GB",
], size=15, bullets=True, space=8)
notes(s, "Adoption has to be easy. Our drop-in package has exactly the API of groupcache's LRU, so switching is "
      "one import line, and rolling back is the same. It is 166 lines of Go. groupcache's own tests pass "
      "unchanged. In money terms, on Wikimedia with a 1 percent cache, that is 82 million fewer backend requests "
      "and about 2.7 terabytes less origin traffic per billion requests.")

# 40 Who benefits
s = content(5, "Real-world usefulness", "Who Benefits: Count Your One-Hit Objects")
rows = [["One-hit share", "Traces", "W / T / L vs LRU", "Mean", "Worst"],
        ["above 30%", "Wikimedia, Meta \u00d73, cluster45", "72 / 26 / 2", "+3.7%", "\u22121.1%"],
        ["below 30%", "cluster10, 26, 50, 53", "22 / 44 / 14", "+1.2%", "\u22129.4%"]]
table(s, 0.6, 1.9, 8.0, rows, col_w=[1.5, 2.9, 1.6, 1.0, 1.0], size=14, row_h=0.55, highlight={1: GREEN_L})
rows = [["One-hit > 30%, byte cache", "Popular / one-hit size", "Gain, object cache", "Gain, byte cache"],
        ["cluster45", "1.1\u00d7", "+0.7%", "+1.8%"],
        ["Wikimedia", "1.5\u00d7", "+11.7%", "+11.6%"],
        ["Meta reag", "4.1\u00d7", "+1.5%", "\u22120.8%"],
        ["Meta rprn", "4.1\u00d7", "+2.6%", "\u22120.8%"],
        ["Meta rnha", "15.6\u00d7", "+2.2%", "\u22122.1%"]]
table(s, 0.6, 3.75, 8.0, rows, col_w=[2.3, 1.9, 1.9, 1.9], size=14, row_h=0.42, highlight={2: GREEN_L, 5: RED_L})
text(s, 0.6, 6.4, 8.0, 0.35, "Meta's popular objects are 4\u201316\u00d7 larger, so evicting one-hit objects frees little byte space.",
     size=12, color=GRAY)
stat(s, 8.95, 1.9, 3.78, 1.5, "\u03c1 0.85\u20130.91", "SIEVE-AD wins where plain SIEVE wins", big_size=26)
stat(s, 8.95, 3.55, 3.78, 1.5, "9 of 22", "bad SIEVE cases repaired by the adaptive rule", big_size=28)
stat(s, 8.95, 5.2, 3.78, 1.5, "12 W / 0 L", "mid-size caches (LRU misses 10\u201330%)", big_size=28, color=GREEN)
notes(s, "We computed traffic statistics from all nine full traces and compared them with the gain. SIEVE-AD wins "
      "where plain SIEVE wins, with a rank correlation of 0.85 to 0.91, and its adaptive rule repairs 9 of the 22 "
      "bad cases. The best single screen is the share of one-hit objects. Above 30 percent, it wins 72, ties 26 and "
      "loses 2, worst minus 1.1 percent. Below 30 percent, the Twitter key-value caches, results are mixed. Meta's "
      "byte-mode loss is explained by size: its popular objects are 4 to 16 times larger than its one-hit objects, "
      "so evicting one-hit objects frees little space. Mid-size caches gain the most: 12 wins and no losses.")

# 41 Bridge -> Verdict
s = content(5, "Real-world usefulness", "Decision Guide: Screen, Then Replay")
rows = [["Your traffic", "Expect", "Action"],
        ["Many one-hit objects, similar sizes (Wikimedia-like)", "large win", "Switch"],
        ["Many one-hit, popular objects much larger, byte cache (Meta-like)", "\u22121 to \u22122% requests", "Don't switch"],
        ["Few one-hit objects (Twitter-like)", "\u22129% to +20%", "Replay logs first"],
        ["Cache already holds nearly everything", "\u22480 gain", "Only for CPU savings"]]
table(s, 0.6, 1.85, 8.0, rows, col_w=[4.3, 1.8, 1.9], size=14, row_h=0.6, highlight={1: GREEN_L, 2: RED_L})
for i, (h_, b) in enumerate([("1  Shadow replay", "a day of your logs through the simulator (minutes)"),
                             ("2  Canary", "a few nodes; watch origin fetches, bytes, p99, heap"),
                             ("3  Roll out or back", "an import or flag switch; a node restarts cold and warms up")]):
    label(s, 0.6 + i * 2.73, 5.15, 2.54, 1.55, [h_, b], fill=TEAL_L if i == 0 else LIGHT, size=15,
          align=PP_ALIGN.LEFT, margin=0.15)
bridge_panel(s, "No formula predicts an unseen trace, so the one-hit share is only a screen; your own replay decides.",
             "So what is our overall verdict, and what is left to do?", 6)
notes(s, "This turns the analysis into a decision guide. Many one-hit objects of similar size, like Wikimedia: switch. "
      "Many one-hit objects but much larger popular objects in a byte-limited cache, like Meta: do not switch. Few "
      "one-hit objects, like Twitter: replay your logs first. A cache that already holds nearly everything: switch "
      "only for the CPU savings. A decision tree tested leave-one-trace-out was no better than guessing, so this is "
      "a screen. The decision is a shadow replay, then a canary, and rolling back is just a switch.")

# =====================================================================
# SECTION 7 - VERDICT
# =====================================================================

# 41 Limitations
s = content(6, "Verdict", "Limitations, Stated Honestly")
lims = [("Twitter KV caches", "ghost costs 10–30% memory at 1.0×; worst −9.4% vs LRU at the smallest sizes"),
        ("Only 9 traces, 3 providers", "no formula predicts an unseen trace; decide by replaying your own logs"),
        ("Meta CDN, byte mode", "−1.2% on requests; bytes tied (popular objects are 4–16× larger)"),
        ("Throughput vs SIEVE", "0.5–0.75× plain SIEVE, though still 1.5–2.6× sharded LRU"),
        ("S3-FIFO is better on average", "in the simulator; SIEVE-AD's edge is its single queue and simplicity"),
        ("One laptop, under WSL", "weak p99 signal (p ≈ 0.03–0.06) unresolved; needs a dedicated Linux box")]
for i, (h_, b) in enumerate(lims):
    x = 0.6 + (i % 2) * 6.15
    y = 1.85 + (i // 2) * 1.65
    shape(s, x, y, 5.95, 1.45, LIGHT)
    circle(s, x + 0.25, y + 0.42, 0.6, str(i + 1), fill=AMBER, size=16)
    text(s, x + 1.1, y + 0.2, 4.7, 0.4, h_, size=17, bold=True, font=HEAD)
    text(s, x + 1.1, y + 0.65, 4.7, 0.75, b, size=14, color=MID)
notes(s, "Our limitations. On tiny key-value objects the ghost costs real memory, so keep it at a quarter to half "
      "size. Small Twitter caches can still lose up to 9.4 percent. Meta CDN in byte mode is slightly worse on "
      "requests, because its popular objects are much larger than its one-hit objects. SIEVE-AD is slower than "
      "plain SIEVE. S3-FIFO is better on average. And we tested on one laptop, so a weak tail-latency signal "
      "remains unresolved.")

# 42 Conclusion
s = content(6, "Verdict", "Conclusion: Seven Questions, Seven Answers")
qa = [("Background", "SIEVE: one queue, one hand, one bit; simpler than LRU"),
      ("Extension 1", "Beats LRU at most sizes (91/67/22), loses on 3 Twitter traces"),
      ("Extension 2", "Two failure modes → SIEVE-AD closes 71.5% of the gap"),
      ("Cost", "Never double; ghost 0.5× keeps 97%; +2.6% vs LRU at equal memory"),
      ("Go cache", "Matches the simulator 32/32; 2.6× sharded LRU, 62% less CPU"),
      ("Real world", "Wikimedia proxy: −10.9% origin requests, −16.7% bytes"),
      ("Verdict", "Switch if one-hit share > 30%; confirm with a shadow replay")]
for i, (sec, ans) in enumerate(qa):
    y = 1.8 + i * 0.7
    circle(s, 0.6, y, 0.52, str(i + 1), fill=TEAL if i < 6 else AMBER, size=14)
    text(s, 1.3, y + 0.08, 2.2, 0.4, sec, size=16, bold=True)
    label(s, 3.5, y, 9.23, 0.54, ans, fill=LIGHT if i < 6 else AMBER_L, size=15, align=PP_ALIGN.LEFT, margin=0.2,
          radius=0.3)
notes(s, "To conclude, one answer per section. SIEVE is simpler than LRU. It beats LRU at most sizes but loses on "
      "three Twitter traces. We found two failure modes and SIEVE-AD fixes 71.5 percent of the gap. It never "
      "doubles storage, and it still wins at equal memory. In real Go code it is much faster than LRU, and in a "
      "real proxy it cuts Wikimedia's origin load by 11 percent. Our verdict: switch when the one-hit share is "
      "high, and confirm with a shadow replay.")

# 43 Future scope
s = content(6, "Verdict", "Future Scope")
fut = [("Auto-sized ghost", "grow or shrink the ghost from the observed ghost-hit rate instead of a fixed 0.5×"),
       ("Size-aware SIEVE-AD", "account for object size at insert, aimed at Meta's large popular objects"),
       ("Combine with S3-FIFO ideas", "a small probation queue for new objects, keeping lock-free hits"),
       ("Production pilot", "shadow replay and canary on real CDN servers, not one laptop under WSL"),
       ("Per-shard adaptation", "let each shard switch protection on its own traffic"),
       ("Upstream", "contribute SieveAdaptive.c to libCacheSim and the drop-in package to open source")]
for i, (h_, b) in enumerate(fut):
    x = 0.6 + (i % 3) * 4.1
    y = 1.9 + (i // 3) * 2.45
    shape(s, x, y, 3.85, 2.2, TEAL_L if i < 3 else LIGHT)
    text(s, x + 0.3, y + 0.25, 3.3, 0.5, h_, size=18, bold=True, font=HEAD)
    text(s, x + 0.3, y + 0.85, 3.3, 1.3, b, size=15, color=MID)
notes(s, "Future work. The ghost size could adapt on its own. A size-aware version could fix the Meta byte-mode "
      "gap. Ideas from S3-FIFO, like a small probation queue, might close the remaining gap while keeping lock-free "
      "hits. The real test is a production pilot. Each shard could adapt separately. And we would like to "
      "contribute the code upstream.")

# 44 References
s = content(6, "Verdict", "References")
refs = [
    "Y. Zhang, J. Yang, Y. Yue, Y. Vigfusson, K. V. Rashmi. SIEVE is Simpler than LRU: an Efficient Turn-Key "
    "Eviction Algorithm for Web Caches. USENIX NSDI 2024.",
    "J. Yang et al. FIFO Queues are All You Need for Cache Eviction (S3-FIFO). ACM SOSP 2023.",
    "N. Megiddo, D. S. Modha. ARC: A Self-Tuning, Low Overhead Replacement Cache. USENIX FAST 2003.",
    "J. Yang, Y. Yue, K. V. Rashmi. A Large Scale Analysis of Hundreds of In-memory Cache Clusters at Twitter. "
    "USENIX OSDI 2020.",
    "H. Che, Y. Tung, Z. Wang. Hierarchical Web Caching Systems: Modeling, Design and Experimental Results. "
    "IEEE JSAC 2002.",
    "libCacheSim: github.com/1a1a11a/libCacheSim  ·  groupcache: github.com/golang/groupcache",
    "memcached: “Replacing the cache replacement algorithm in memcached” (modern LRU), memcached.org blog.",
]
for i, r in enumerate(refs):
    y = 1.85 + i * 0.7
    text(s, 0.6, y, 0.5, 0.5, f"[{i + 1}]", size=15, bold=True, color=TEAL)
    text(s, 1.2, y, 11.5, 0.65, r, size=14, color=NAVY)
notes(s, "These are our main references: the SIEVE paper, S3-FIFO and ARC, which we compared against, the "
      "Twitter cache study that the traces come from, the Che approximation we used to model LRU, and the "
      "libCacheSim and groupcache code bases.")

# 45 Q&A
s = content(6, "Thank you", "", dark=True)
text(s, 0.9, 1.9, 11.5, 1.2, "Questions?", size=60, color=WHITE, bold=True, font=HEAD)
text(s, 0.9, 3.15, 11.0, 0.8, "SIEVE mostly beats LRU. SIEVE-AD fixes most of where it does not, "
     "for a small memory cost, and it works in real code on real traffic.", size=20, color=ICE)
for i, (big, small) in enumerate([("71.5%", "of SIEVE's gap to LRU closed"), ("+2.6%", "vs LRU at equal memory"),
                                  ("2.6×", "sharded LRU throughput"), ("−10.9%", "origin requests, Wikimedia")]):
    x = 0.9 + i * 3.0
    text(s, x, 4.6, 2.8, 0.8, big, size=36, color=AMBER, bold=True, font=HEAD)
    text(s, x, 5.4, 2.8, 0.6, small, size=14, color=WHITE)
text(s, 0.9, 6.3, 11, 0.4, "Aryan Rana (2026MCS2489)  ·  Soham Malvadkar (2026MCS2493)", size=14, color=ICE)
notes(s, "Thank you. To sum up in one line: SIEVE mostly beats LRU, SIEVE-AD fixes most of where it does not for a "
      "small memory cost, and it works in real code on real traffic. We are happy to take questions. Backup slides "
      "follow with the full equal-memory table, the tail-latency investigation, and a map of the code.")

# =====================================================================
# BACKUP
# =====================================================================

# 46 B1 equal memory per trace
s = content(None, "Backup B1", "Equal Memory, Trace by Trace")
rows = [["Trace", "Dataset", "Mean", "Worst", "Best", "Backend req saved / 1M"],
        ["cluster10", "Twitter", "−0.00%", "−0.04%", "+0.00%", "−15"],
        ["cluster26", "Twitter", "−1.00%", "−6.25%", "+0.00%", "−2,760"],
        ["cluster45", "Twitter", "+0.66%", "−1.09%", "+1.97%", "3,280"],
        ["cluster50", "Twitter", "+0.34%", "−9.41%", "+6.01%", "−995"],
        ["cluster53", "Twitter", "+5.52%", "−2.12%", "+20.76%", "19,100"],
        ["meta_reag", "Meta CDN", "+1.51%", "−0.22%", "+2.43%", "5,880"],
        ["meta_rnha", "Meta CDN", "+2.18%", "−0.11%", "+4.60%", "11,855"],
        ["meta_rprn", "Meta CDN", "+2.56%", "−0.06%", "+4.43%", "12,815"],
        ["wiki_2019t", "Wikimedia", "+11.69%", "+0.22%", "+18.48%", "51,490"]]
table(s, 0.6, 1.85, 12.13, rows, col_w=[1.8, 1.8, 1.7, 1.7, 1.7, 3.43], size=14, row_h=0.46,
      highlight={9: GREEN_L, 2: RED_L})
text(s, 0.6, 6.55, 12.1, 0.4, "SIEVE-AD (ghost 0.5×, 16 B entries) vs LRU given the ghost's memory; 20 sizes per "
     "trace. CDN traces never lose more than 0.22%.", size=12, color=GRAY)
notes(s, "Backup. Per trace, at equal memory with a half-size ghost. Wikimedia gains most, about 12 percent on "
      "average. Meta CDN gains 1.5 to 2.6 percent. All losses beyond 1 percent are on Twitter traces, especially "
      "cluster26 and small cluster50 caches.")

# 47 B2 p99
s = content(None, "Backup B2", "The Wikimedia p99 Spikes: What We Ruled Out")
checks = [("The cache?", "No. An insert holds its shard lock for at most 0.5 ms (3.7 µs at p99.9); the hand never scans more than 140 nodes (cmd/lockprobe).", GREEN),
          ("Garbage collection?", "No. SIEVE-AD's GC pauses are no longer than LRU's, and it runs fewer GCs (gctrace logs).", GREEN),
          ("The machine?", "Partly. With the run order reversed, LRU and SIEVE also reached 13–21 ms.", AMBER),
          ("What is left", "SIEVE-AD exceeded 13 ms in 8 of 14 runs vs 3 of 14 for the others (p ≈ 0.03–0.06): weak, unresolved on WSL.", RED)]
for i, (h_, b, col) in enumerate(checks):
    y = 1.85 + i * 1.22
    circle(s, 0.6, y + 0.2, 0.62, "✓" if col == GREEN else ("~" if col == AMBER else "?"), fill=col, size=18)
    text(s, 1.5, y + 0.1, 3.0, 0.45, h_, size=18, bold=True, font=HEAD)
    text(s, 4.5, y + 0.12, 8.2, 0.95, b, size=15, color=MID)
notes(s, "Backup. Some SIEVE-AD runs on Wikimedia had p99 spikes of 15 to 75 milliseconds. We ruled out the cache "
      "with a lock probe, ruled out garbage collection, and found that LRU and SIEVE also spike when run later. A "
      "weak difference remains that we cannot settle on a laptop. In a real deployment, watch p99 in the canary.")

# 48 B3 code map
s = content(None, "Backup B3", "Codebase Map")
rows = [["Path (versions/v3_concurrent_cache/)", "What it is", "Section"],
        ["experiments/run_sweep.py, analyze.py", "720-run sweep and analysis", "Extension 1"],
        ["extension/libcachesim_patch/SieveAdaptive.c", "SIEVE-AD in C (cachesim: sieve-ad)", "Extension 2"],
        ["extension/diagnose.sh, run_eval.py", "diagnosis and 180-point evaluation", "Extension 2"],
        ["extension/tradeoff/", "ghost cost, ghost size, equal memory, bytes", "Cost"],
        ["concurrent/cache/", "Go LRU, SIEVE, SIEVE-AD, sharding", "Go cache"],
        ["concurrent/cmd/bench, validate", "throughput benchmark, 32-case validation", "Go cache"],
        ["concurrent/cmd/proxy, loadgen, origin", "caching-proxy demo", "Real world"],
        ["concurrent/dropin/lru", "groupcache-compatible drop-in (166 lines)", "Real world"],
        ["adoption/README.md, cost_model.py", "the adoption case", "Verdict"]]
table(s, 0.6, 1.85, 12.13, rows, col_w=[5.0, 5.0, 2.13], size=14, row_h=0.47)
notes(s, "Backup. A map from each section of the talk to the code that produced it, so we can open any file if "
      "asked.")

n = save(OUT)
print(f"wrote {OUT} ({n} slides)")
