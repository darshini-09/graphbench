import numpy as np


def percentiles(latencies_ms, ps=(50, 95)):
    if not latencies_ms:
        return {f"p{p}": None for p in ps}
    arr = np.array(latencies_ms)
    return {f"p{p}": round(float(np.percentile(arr, p)), 2) for p in ps}


def summarize(latencies_ms, errors=0, total_attempted=None):
    total_attempted = total_attempted or (len(latencies_ms) + errors)
    out = {
        "n": len(latencies_ms),
        "errors": errors,
        "error_rate": round(errors / total_attempted, 4) if total_attempted else 0,
    }
    out.update(percentiles(latencies_ms))
    if latencies_ms:
        out["mean_ms"] = round(float(np.mean(latencies_ms)), 2)
    return out
