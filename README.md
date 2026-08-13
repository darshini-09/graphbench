# Graph Database Cloud Benchmark: CognoDB vs. 3 Alternatives

A reproducible benchmark comparing **CognoDB Cloud** against three other
graph database platforms chosen for genuine architectural diversity —
managed cloud (Cypher), managed cloud (AQL), and embedded — on the same
dataset, the same workloads, and comparable resource limits.

Built for the Wexa AI CognoDB benchmarking take-home assignment.

---

## Platforms compared

| Platform | Type | Query language | Resource tier used |
|---|---|---|---|
| **CognoDB Cloud** | Managed cloud | openCypher (Bolt) | Free c0 — 0.5 vCPU, 256MB RAM, 1GB disk |
| **Neo4j AuraDB Free** | Managed cloud | openCypher (Bolt) | Free tier — up to 50k nodes / 175k relationships |
| **ArangoDB Oasis** | Managed cloud | AQL | Free-to-try (14-day) — smallest configurable size |
| **Kuzu** | Embedded (in-process) | Cypher-like dialect | Runs on this machine's own CPU/RAM — see caveats |

**Why these four:** CognoDB and Neo4j AuraDB Free isolate the effect of
*which vendor* runs an otherwise-identical Cypher/Bolt stack. ArangoDB adds
a genuinely different query language (AQL) and storage engine, so the
comparison isn't just "four flavors of the same thing." Kuzu adds a third
architecture entirely — no network hop, no server process — which matters
because it isolates how much of any cloud platform's latency is inherent
to the query engine versus the network round-trip to a managed service.

**On resource fairness:** CognoDB, AuraDB, and ArangoDB Oasis all run on
comparably-sized free tiers, documented above. Kuzu is embedded and
therefore uses this machine's full CPU/RAM rather than a capped allocation
— this is a genuine methodology limitation, stated honestly rather than
hidden: Kuzu's numbers should be read as "best case, no network, no
resource ceiling" rather than a strictly fair apples-to-apples comparison
with the three cloud tiers. Its value here is architectural contrast, not
a literal tier-for-tier comparison.

---

## Dataset

**Source:** [SNAP Brightkite](https://snap.stanford.edu/data/loc-Brightkite.html)
(Stanford Large Network Dataset Collection) — a real location-based social
network's friendship graph.

 
- **58,228 nodes / 214,078 edges** in the original SNAP file, resampled
  down to **40,759 nodes / 211,224 relationships** (`--sample-frac 0.7`)
  to fit under Neo4j AuraDB Free's hard 400,000-relationship cap — the
  same sampled dataset was then used for every platform, to keep the
  comparison fair.
- Each node was given one synthetic property, `country` (randomly assigned
  from a fixed list of 20 country codes), since the raw dataset has no
  categorical attribute of its own — this gives every platform something
  to index, filter, and aggregate on for the lookup/aggregation workloads.
- Loaded identically into every platform via `data/download_dataset.py` →
  `data/raw/nodes.csv` + `data/raw/edges.csv`.

---

## Workloads measured

| Category | What's measured |
|---|---|
| Data loading | Wall-clock load time, nodes/sec, relationships/sec |
| 1/2/3-hop traversal | p50 / p95 latency, 100 iterations each, random start nodes |
| Point lookup | p50 / p95 latency by primary key |
| Filtered lookup | p50 / p95 latency, indexed on `country` |
| Aggregation | p50 / p95 latency, count of users grouped by `country` |
| Mixed concurrent read/write | Sustained ops/sec at N concurrent clients, 80/20 read/write mix |
| Footprint | Whatever each platform exposes about storage/memory — `"not observable"` stated explicitly where it isn't |

All read workloads run a 10-iteration warm-up (not counted) before the
timed run, and every platform is asked about the **same** randomly-sampled
500 start node IDs (fixed seed), so no platform gets an easier or harder
sample by chance.

---

## Project structure

```
graphbench/
├── run_benchmark.py         # CLI: --load and/or --benchmark per platform
├── adapters/
│   ├── base.py               # Shared interface every platform implements
│   ├── bolt_cypher_adapter.py  # CognoDB + Neo4j AuraDB (same driver, same Cypher)
│   ├── arangodb_adapter.py    # ArangoDB, hand-written in AQL
│   └── kuzu_adapter.py         # Kuzu, embedded
├── harness/
│   ├── stats.py                # p50/p95 percentile calculation
│   ├── workload_runner.py       # Warm-up + timed iterations + concurrency
│   └── report.py                 # results/*.json -> markdown tables
├── data/
│   └── download_dataset.py        # Downloads + prepares the Brightkite dataset
├── results/                        # One JSON file per platform (generated)
├── requirements.txt
└── .env.example
```

---

## Setup

### 1. Provision every platform

- **CognoDB**: sign up at [console.cognodb.com/signup](https://console.cognodb.com/signup), create a free c0 instance.
- **Neo4j AuraDB Free**: sign up at [console.neo4j.io](https://console.neo4j.io), create a free instance.
- **ArangoDB Oasis**: sign up at [cloud.arangodb.com](https://cloud.arangodb.com), create a free 14-day deployment.
- **Kuzu**: nothing to provision — it's embedded, just needs `pip install kuzu`.

Copy `.env.example` to `.env` and fill in each platform's connection details.

### 2. Install dependencies

```bash
python -m venv .venv
.venv\Scripts\Activate.ps1        # Windows PowerShell
pip install -r requirements.txt
```

### 3. Download and prepare the dataset

```bash
python data/download_dataset.py
```

### 4. Run the benchmark against each platform

```bash
python run_benchmark.py --platform cognodb --load --benchmark
python run_benchmark.py --platform auradb --load --benchmark
python run_benchmark.py --platform arangodb --load --benchmark
python run_benchmark.py --platform kuzu --load --benchmark
```

Each run writes `results/<platform>.json`.

### 5. Generate the results tables

```bash
python -m harness.report
```

Paste the printed markdown into the **Results** section below.

---

## Results

_Run the steps above, then paste the output of `python -m harness.report` here._

```
[results tables go here]
```
## Data loading

| Platform | Nodes | Relationships | Load time (s) | Nodes/sec | Rels/sec |
|---|---|---|---|---|---|
| arangodb | 40759 | 211224 | 95.17 | 428.27 | 2219.39 |
| auradb | 40759 | 211224 | 27.42 | 1486.68 | 7704.38 |
| cognodb | 40759 | 211224 | 50.26 | 810.92 | 4202.41 |
| kuzu | 40759 | 211224 | 241.79 | 168.57 | 873.59 |

## Traversals & lookups

**1-hop traversal**

| Platform | p50 (ms) | p95 (ms) | mean (ms) | errors |
|---|---|---|---|---|
| arangodb | 262.98 | 300.37 | 272.24 | 0 |
| auradb | 138.85 | 152.92 | 141.65 | 0 |
| cognodb | 276.92 | 305.13 | 281.98 | 0 |
| kuzu | 8.9 | 13.15 | 9.12 | 0 |

**2-hop traversal**

| Platform | p50 (ms) | p95 (ms) | mean (ms) | errors |
|---|---|---|---|---|
| arangodb | 263.95 | 301.65 | 273.12 | 0 |
| auradb | 138.81 | 149.1 | 140.92 | 0 |
| cognodb | 291.28 | 312.64 | 293.16 | 0 |
| kuzu | 12.42 | 18.5 | 12.93 | 0 |

**3-hop traversal**

| Platform | p50 (ms) | p95 (ms) | mean (ms) | errors |
|---|---|---|---|---|
| arangodb | 266.64 | 304.37 | 275.42 | 0 |
| auradb | 145.33 | 185.13 | 150.27 | 0 |
| cognodb | 309.06 | 664.7 | 350.9 | 0 |
| kuzu | 16.6 | 53.26 | 20.78 | 0 |

**Point lookup**

| Platform | p50 (ms) | p95 (ms) | mean (ms) | errors |
|---|---|---|---|---|
| arangodb | 260.93 | 289.69 | 264.86 | 0 |
| auradb | 115.99 | 165.24 | 124.12 | 0 |
| cognodb | 268.35 | 300.8 | 277.58 | 0 |
| kuzu | 0.88 | 0.98 | 0.88 | 0 |

**Filtered/indexed lookup**

| Platform | p50 (ms) | p95 (ms) | mean (ms) | errors |
|---|---|---|---|---|
| arangodb | 261.9 | 300.1 | 267.65 | 0 |
| auradb | 141.32 | 149.52 | 130.0 | 0 |
| cognodb | 297.02 | 301.1 | 297.25 | 0 |
| kuzu | 1.57 | 2.11 | 1.65 | 0 |

**Aggregation (count by country)**

| Platform | p50 (ms) | p95 (ms) | mean (ms) | errors |
|---|---|---|---|---|
| arangodb | 282.4 | 497.26 | 338.95 | 0 |
| auradb | 151.9 | 166.68 | 153.63 | 0 |
| cognodb | 326.24 | 344.96 | 323.98 | 0 |
| kuzu | 5.43 | 7.48 | 5.79 | 0 |

## Mixed concurrent read/write

| Platform | Concurrency | Throughput (ops/sec) | p50 latency (ms) | p95 latency (ms) | Errors |
|---|---|---|---|---|---|
| arangodb | 10 | 35.88 | 264.89 | 315.61 | 0 |
| auradb | 10 | 14.41 | 545.53 | 1527.81 | 0 |
| cognodb | 10 | 32.11 | 284.29 | 430.27 | 0 |
| kuzu | 10 | 163.76 | 45.37 | 171.35 | 0 |

## Footprint

| Platform | Footprint |
|---|---|
| arangodb | {'available': True, 'collection_stats': {'indexes': {'count': 2, 'size': 2063380}, 'documents_size': 3236266, 'cache_in_use': False, 'cache_size': 0, 'cache_usage': 0}} |
| auradb | {'available': True, 'components': [{'name': 'Neo4j Kernel', 'versions': ['5.27-aura']}, {'name': 'Cypher', 'versions': ['5', '25']}]} |
| cognodb | Store size / memory not exposed via this driver call on this platform. |
| kuzu | {'available': True, 'on_disk_size_mb': 16.26} |

---

## Analysis

_After running the benchmark, fill this in: which platform loaded fastest
and why (batching strategy, network proximity)? Did traversal latency grow
linearly or worse with hop depth on each platform? Did the embedded (Kuzu)
numbers dramatically outperform the cloud platforms, and does that match
the "no network round-trip" expectation? Were any platforms throttled
under concurrency, and at what client count did throughput plateau or
errors start appearing?_

---

## Caveats and known limitations

- Kuzu's resource usage isn't capped to match the cloud tiers (see
  "Platforms compared" above) — its numbers reflect this machine's full
  local resources, not a resource-equivalent comparison.
- Free-tier cloud platforms may throttle or rate-limit under sustained
  load; if any platform's concurrent workload showed errors or a
  throughput plateau, note the specific numbers here rather than
  smoothing over them.
- Network latency to each cloud platform depends on which region was
  selected at signup relative to where this benchmark was run from —
  state each platform's region here.
- ArangoDB Oasis's free-to-try deployment expires after 14 days — results
  were captured on [DATE].
