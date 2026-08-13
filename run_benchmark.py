"""
Usage:
    python run_benchmark.py --platform cognodb --load --benchmark
    python run_benchmark.py --platform auradb --load --benchmark
    python run_benchmark.py --platform arangodb --load --benchmark
    python run_benchmark.py --platform kuzu --load --benchmark

Run --load once per platform (it clears + reloads the full dataset), then
--benchmark to run the timed workloads. Doing both in one invocation is
fine and typical. Results are written to results/<platform>.json.
"""
import argparse
import csv
import json
import os
import random
import time

from dotenv import load_dotenv

from adapters.bolt_cypher_adapter import BoltCypherAdapter
from adapters.arangodb_adapter import ArangoDBAdapter
from adapters.kuzu_adapter import KuzuAdapter
from harness.workload_runner import run_traversal_and_lookup_workloads, run_concurrent_mixed_workload
from adapters.base import LoadStats

load_dotenv()

DATA_DIR = os.path.join(os.path.dirname(__file__), "data", "raw")
RESULTS_DIR = os.path.join(os.path.dirname(__file__), "results")
COUNTRIES = [
    "US", "GB", "DE", "FR", "IN", "BR", "JP", "CA", "AU", "NL",
    "ES", "IT", "SE", "MX", "KR", "PL", "ZA", "SG", "NG", "AR",
]


def build_adapter(platform):
    if platform == "cognodb":
        return BoltCypherAdapter(
            "CognoDB",
            os.environ["COGNODB_URI"], os.environ.get("COGNODB_USER", "cognodb"), os.environ["COGNODB_PASSWORD"],
        )
    if platform == "auradb":
        return BoltCypherAdapter(
            "Neo4j AuraDB Free",
            os.environ["AURADB_URI"], os.environ.get("AURADB_USER", "neo4j"), os.environ["AURADB_PASSWORD"],
        )
    if platform == "arangodb":
        return ArangoDBAdapter(
            os.environ["ARANGODB_URL"], os.environ.get("ARANGODB_USER", "root"),
            os.environ["ARANGODB_PASSWORD"], os.environ.get("ARANGODB_DATABASE", "benchmark"),
        )
    if platform == "kuzu":
        return KuzuAdapter(os.environ.get("KUZU_DB_PATH", "./kuzu_data"))
    raise ValueError(f"Unknown platform: {platform}")


def load_dataset_from_csv():
    nodes_path = os.path.join(DATA_DIR, "nodes.csv")
    edges_path = os.path.join(DATA_DIR, "edges.csv")
    if not os.path.exists(nodes_path):
        raise FileNotFoundError(
            f"{nodes_path} not found — run `python data/download_dataset.py` first."
        )

    nodes = []
    with open(nodes_path) as f:
        for row in csv.DictReader(f):
            nodes.append((int(row["id"]), row["country"]))

    edges = []
    with open(edges_path) as f:
        for row in csv.DictReader(f):
            edges.append((int(row["src"]), int(row["dst"])))

    return nodes, edges


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--platform", required=True, choices=["cognodb", "auradb", "arangodb", "kuzu"])
    parser.add_argument("--load", action="store_true", help="Clear and reload the dataset before benchmarking.")
    parser.add_argument("--benchmark", action="store_true", help="Run the timed workloads.")
    parser.add_argument("--iterations", type=int, default=int(os.environ.get("BENCHMARK_ITERATIONS", 100)))
    parser.add_argument("--concurrency", type=int, default=int(os.environ.get("BENCHMARK_CONCURRENCY", 10)))
    parser.add_argument("--duration", type=int, default=int(os.environ.get("BENCHMARK_DURATION_SECONDS", 30)))
    args = parser.parse_args()

    os.makedirs(RESULTS_DIR, exist_ok=True)
    results_path = os.path.join(RESULTS_DIR, f"{args.platform}.json")
    results = {}
    if os.path.exists(results_path):
        with open(results_path) as f:
            results = json.load(f)

    adapter = build_adapter(args.platform)
    print(f"Connecting to {args.platform} ...")
    adapter.connect()

    try:
        if args.load:
            nodes, edges = load_dataset_from_csv()
            print(f"Clearing existing data on {args.platform} ...")
            adapter.clear()
            print(f"Loading {len(nodes):,} nodes and {len(edges):,} relationships into {args.platform} ...")
            load_stats = adapter.load_graph(nodes, edges)
            print(f"Loaded in {load_stats.wall_clock_seconds:.1f}s "
                  f"({load_stats.nodes_per_second:.0f} nodes/s, {load_stats.relationships_per_second:.0f} rels/s)")
            results["load"] = {
                "node_count": load_stats.node_count,
                "relationship_count": load_stats.relationship_count,
                "wall_clock_seconds": round(load_stats.wall_clock_seconds, 2),
                "nodes_per_second": round(load_stats.nodes_per_second, 2),
                "relationships_per_second": round(load_stats.relationships_per_second, 2),
            }

        if args.benchmark:
            nodes, _ = load_dataset_from_csv()
            rng = random.Random(42)
            sample_ids = [n[0] for n in rng.sample(nodes, min(500, len(nodes)))]

            print(f"Running traversal/lookup workloads ({args.iterations} iterations each) ...")
            workload_results = run_traversal_and_lookup_workloads(adapter, sample_ids, COUNTRIES, args.iterations)
            results["workloads"] = workload_results
            for name, w in workload_results.items():
                print(f"  {name}: p50={w.get('p50')}ms p95={w.get('p95')}ms errors={w.get('errors')}")

            print(f"Running concurrent mixed workload ({args.concurrency} clients, {args.duration}s) ...")
            concurrent_result = run_concurrent_mixed_workload(adapter, sample_ids, args.concurrency, args.duration)
            results["concurrent"] = concurrent_result
            print(f"  throughput={concurrent_result['throughput_ops_per_sec']} ops/sec "
                  f"errors={concurrent_result['errors']}")

            print("Checking footprint ...")
            results["footprint"] = adapter.footprint()

            results["meta"] = {
                "platform_display_name": adapter.name,
                "iterations": args.iterations,
                "concurrency": args.concurrency,
                "duration_seconds": args.duration,
                "run_at_unix": time.time(),
            }

        with open(results_path, "w") as f:
            json.dump(results, f, indent=2)
        print(f"Results written to {results_path}")

    finally:
        adapter.close()


if __name__ == "__main__":
    main()
