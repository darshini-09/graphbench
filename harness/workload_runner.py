"""
Runs the required workloads (1/2/3-hop traversal, point lookup, filtered
lookup, aggregation, mixed concurrent read/write) against one connected
adapter, and returns a dict ready to be dumped to JSON / fed to the report
generator.

Methodology notes (also restated in the README):
- Every read workload does a short warm-up pass first (not counted), then
  BENCHMARK_ITERATIONS timed iterations, each against a randomly chosen
  start node — so results reflect steady-state performance, not a single
  lucky/unlucky query.
- Start node IDs are drawn from the SAME fixed random seed across every
  platform, so every platform is quizzed about the same nodes.
- Failed iterations are counted as errors, not silently dropped.
"""
import random
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

from harness.stats import summarize

WARMUP_ITERATIONS = 10


def _timed_run(fn, *args):
    start = time.perf_counter()
    fn(*args)
    return (time.perf_counter() - start) * 1000  # ms


def _run_single_client_workload(name, fn, sample_ids, iterations, seed=1234):
    rng = random.Random(seed)
    ids_for_run = [rng.choice(sample_ids) for _ in range(WARMUP_ITERATIONS + iterations)]

    # warm-up, not counted
    for node_id in ids_for_run[:WARMUP_ITERATIONS]:
        try:
            fn(node_id)
        except Exception:
            pass

    latencies, errors = [], 0
    for node_id in ids_for_run[WARMUP_ITERATIONS:]:
        try:
            latencies.append(_timed_run(fn, node_id))
        except Exception:
            errors += 1

    return {"workload": name, **summarize(latencies, errors, iterations)}


def run_traversal_and_lookup_workloads(adapter, node_ids, countries, iterations):
    results = {}

    results["1_hop"] = _run_single_client_workload("1_hop", adapter.query_1hop, node_ids, iterations, seed=1)
    results["2_hop"] = _run_single_client_workload("2_hop", adapter.query_2hop, node_ids, iterations, seed=2)
    results["3_hop"] = _run_single_client_workload("3_hop", adapter.query_3hop, node_ids, iterations, seed=3)
    results["point_lookup"] = _run_single_client_workload(
        "point_lookup", adapter.point_lookup, node_ids, iterations, seed=4
    )

    rng = random.Random(5)
    country_ids = [rng.choice(countries) for _ in range(WARMUP_ITERATIONS + iterations)]
    for c in country_ids[:WARMUP_ITERATIONS]:
        try:
            adapter.filtered_lookup(c)
        except Exception:
            pass
    latencies, errors = [], 0
    for c in country_ids[WARMUP_ITERATIONS:]:
        try:
            latencies.append(_timed_run(adapter.filtered_lookup, c))
        except Exception:
            errors += 1
    results["filtered_lookup"] = {"workload": "filtered_lookup", **summarize(latencies, errors, iterations)}

    # aggregation: run it `iterations` times too (small dataset, but still
    # measures the platform's group-by execution consistently)
    latencies, errors = [], 0
    for _ in range(iterations):
        try:
            start = time.perf_counter()
            adapter.aggregation()
            latencies.append((time.perf_counter() - start) * 1000)
        except Exception:
            errors += 1
    results["aggregation"] = {"workload": "aggregation", **summarize(latencies, errors, iterations)}

    return results


def run_concurrent_mixed_workload(adapter, node_ids, concurrency, duration_seconds, read_write_ratio=0.8):
    """Fires `concurrency` threads hammering the adapter for duration_seconds.
    read_write_ratio=0.8 means ~80% reads (1-hop), ~20% writes (visit-count
    touch). Reports sustained throughput and read-latency percentiles.
    Note: this measures the DRIVER's client-side concurrency, which is the
    fairest thing to compare across platforms with different server-side
    threading models — stated explicitly here since it's a real methodology
    choice, not the only valid one."""
    stop_at = time.perf_counter() + duration_seconds
    rng_seed_base = 9000

    def worker(worker_id):
        rng = random.Random(rng_seed_base + worker_id)
        local_latencies = []
        local_ops = 0
        local_errors = 0
        while time.perf_counter() < stop_at:
            node_id = rng.choice(node_ids)
            is_read = rng.random() < read_write_ratio
            try:
                t0 = time.perf_counter()
                if is_read:
                    adapter.query_1hop(node_id)
                else:
                    adapter.write_touch(node_id)
                local_latencies.append((time.perf_counter() - t0) * 1000)
                local_ops += 1
            except Exception:
                local_errors += 1
        return local_latencies, local_ops, local_errors

    all_latencies = []
    total_ops = 0
    total_errors = 0

    with ThreadPoolExecutor(max_workers=concurrency) as pool:
        futures = [pool.submit(worker, i) for i in range(concurrency)]
        actual_start = time.perf_counter()
        for f in as_completed(futures):
            lat, ops, errs = f.result()
            all_latencies.extend(lat)
            total_ops += ops
            total_errors += errs
        actual_elapsed = time.perf_counter() - actual_start

    return {
        "workload": "concurrent_mixed",
        "concurrency": concurrency,
        "duration_seconds": round(actual_elapsed, 2),
        "read_write_ratio": read_write_ratio,
        "total_ops": total_ops,
        "errors": total_errors,
        "throughput_ops_per_sec": round(total_ops / actual_elapsed, 2) if actual_elapsed else 0,
        **{f"latency_{k}": v for k, v in summarize(all_latencies).items()},
    }
