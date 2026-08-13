"""
Reproduces the concurrent workload's errors on a small scale and prints the
FULL exception for the first few failures, instead of the benchmark
harness's silent error counting.

Run:  python debug_arangodb.py
"""
import csv
import os
import random
from concurrent.futures import ThreadPoolExecutor, as_completed

from dotenv import load_dotenv
from adapters.arangodb_adapter import ArangoDBAdapter

load_dotenv()

adapter = ArangoDBAdapter(
    os.environ["ARANGODB_URL"], os.environ.get("ARANGODB_USER", "root"),
    os.environ["ARANGODB_PASSWORD"], os.environ.get("ARANGODB_DATABASE", "benchmark"),
)
adapter.connect()

# Use REAL node IDs from the actual dataset, not an arbitrary guessed range.
nodes_path = os.path.join("data", "raw", "nodes.csv")
with open(nodes_path) as f:
    all_ids = [int(row["id"]) for row in csv.DictReader(f)]
sample_ids = random.sample(all_ids, 200)

errors_seen = []


def worker(worker_id):
    rng = random.Random(worker_id)
    for _ in range(20):
        node_id = rng.choice(sample_ids)
        try:
            if rng.random() < 0.8:
                adapter.query_1hop(node_id)
            else:
                adapter.write_touch(node_id)
        except Exception as e:
            errors_seen.append(f"{type(e).__name__}: {e}")


print("Firing 10 concurrent workers, 20 ops each...")
with ThreadPoolExecutor(max_workers=10) as pool:
    futures = [pool.submit(worker, i) for i in range(10)]
    for f in as_completed(futures):
        f.result()

print(f"\nTotal errors: {len(errors_seen)}")
print("First 5 distinct error messages:")
seen = set()
for e in errors_seen:
    if e not in seen:
        print(" -", e)
        seen.add(e)
    if len(seen) >= 5:
        break