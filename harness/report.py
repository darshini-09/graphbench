"""
Reads every results/<platform>.json file and prints markdown tables ready
to paste into the README's results section. Run standalone:

    python -m harness.report
"""
import json
import os

RESULTS_DIR = os.path.join(os.path.dirname(__file__), "..", "results")


def load_all_results():
    results = {}
    for fname in sorted(os.listdir(RESULTS_DIR)):
        if fname.endswith(".json"):
            with open(os.path.join(RESULTS_DIR, fname)) as f:
                results[fname.replace(".json", "")] = json.load(f)
    return results


def table_load_stats(results):
    lines = ["| Platform | Nodes | Relationships | Load time (s) | Nodes/sec | Rels/sec |",
             "|---|---|---|---|---|---|"]
    for platform, data in results.items():
        load = data.get("load", {})
        lines.append(
            f"| {platform} | {load.get('node_count', '-')} | {load.get('relationship_count', '-')} | "
            f"{load.get('wall_clock_seconds', '-')} | {load.get('nodes_per_second', '-')} | "
            f"{load.get('relationships_per_second', '-')} |"
        )
    return "\n".join(lines)


def table_workload(results, workload_key, title):
    lines = [f"**{title}**", "", "| Platform | p50 (ms) | p95 (ms) | mean (ms) | errors |", "|---|---|---|---|---|"]
    for platform, data in results.items():
        w = data.get("workloads", {}).get(workload_key, {})
        lines.append(
            f"| {platform} | {w.get('p50', '-')} | {w.get('p95', '-')} | "
            f"{w.get('mean_ms', '-')} | {w.get('errors', '-')} |"
        )
    return "\n".join(lines)


def table_concurrent(results):
    lines = ["| Platform | Concurrency | Throughput (ops/sec) | p50 latency (ms) | p95 latency (ms) | Errors |",
             "|---|---|---|---|---|---|"]
    for platform, data in results.items():
        c = data.get("concurrent", {})
        lines.append(
            f"| {platform} | {c.get('concurrency', '-')} | {c.get('throughput_ops_per_sec', '-')} | "
            f"{c.get('latency_p50', '-')} | {c.get('latency_p95', '-')} | {c.get('errors', '-')} |"
        )
    return "\n".join(lines)


def table_footprint(results):
    lines = ["| Platform | Footprint |", "|---|---|"]
    for platform, data in results.items():
        fp = data.get("footprint", {})
        note = fp if fp.get("available") else fp.get("note", "not observable")
        lines.append(f"| {platform} | {note} |")
    return "\n".join(lines)


if __name__ == "__main__":
    results = load_all_results()
    if not results:
        print(f"No results found in {RESULTS_DIR} — run run_benchmark.py for each platform first.")
    else:
        print("## Data loading\n")
        print(table_load_stats(results))
        print("\n## Traversals & lookups\n")
        for key, title in [
            ("1_hop", "1-hop traversal"), ("2_hop", "2-hop traversal"), ("3_hop", "3-hop traversal"),
            ("point_lookup", "Point lookup"), ("filtered_lookup", "Filtered/indexed lookup"),
            ("aggregation", "Aggregation (count by country)"),
        ]:
            print(table_workload(results, key, title))
            print()
        print("## Mixed concurrent read/write\n")
        print(table_concurrent(results))
        print("\n## Footprint\n")
        print(table_footprint(results))
