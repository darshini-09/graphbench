"""
Downloads the SNAP Brightkite social network (loc-brightkite_edges.txt.gz)
and prepares it for loading into every graph platform.

Source: https://snap.stanford.edu/data/loc-Brightkite.html
Full graph: 58,228 nodes, 214,078 edges (undirected friendship network) —
already sits comfortably in the 100k-500k relationship range the assignment
asks for, so no further sampling is needed by default. Use --sample-frac to
shrink it further if a platform's free tier can't hold the full graph.

Output (written to data/raw/):
  nodes.csv  -> id,country            (country is a synthetic property we
                                        add ourselves, so every platform has
                                        something to index/filter/aggregate on —
                                        the raw dataset has no such attribute)
  edges.csv  -> src,dst

Run:  python data/download_dataset.py [--sample-frac 0.5]
"""
import argparse
import csv
import gzip
import os
import random
import urllib.request

SOURCE_URL = "https://snap.stanford.edu/data/loc-brightkite_edges.txt.gz"
RAW_DIR = os.path.join(os.path.dirname(__file__), "raw")
GZ_PATH = os.path.join(RAW_DIR, "loc-brightkite_edges.txt.gz")

COUNTRIES = [
    "US", "GB", "DE", "FR", "IN", "BR", "JP", "CA", "AU", "NL",
    "ES", "IT", "SE", "MX", "KR", "PL", "ZA", "SG", "NG", "AR",
]


def download():
    os.makedirs(RAW_DIR, exist_ok=True)
    if os.path.exists(GZ_PATH):
        print(f"Already downloaded: {GZ_PATH}")
        return
    print(f"Downloading {SOURCE_URL} ...")
    urllib.request.urlretrieve(SOURCE_URL, GZ_PATH)
    print("Download complete.")


def parse_edges():
    edges = []
    nodes = set()
    with gzip.open(GZ_PATH, "rt") as f:
        for line in f:
            if line.startswith("#"):
                continue
            parts = line.strip().split()
            if len(parts) != 2:
                continue
            src, dst = int(parts[0]), int(parts[1])
            edges.append((src, dst))
            nodes.add(src)
            nodes.add(dst)
    return sorted(nodes), edges


def sample(nodes, edges, frac, seed=42):
    if frac >= 1.0:
        return nodes, edges
    random.seed(seed)
    keep_nodes = set(random.sample(nodes, int(len(nodes) * frac)))
    kept_edges = [(s, d) for (s, d) in edges if s in keep_nodes and d in keep_nodes]
    return sorted(keep_nodes), kept_edges


def write_csvs(nodes, edges):
    random.seed(7)
    nodes_path = os.path.join(RAW_DIR, "nodes.csv")
    edges_path = os.path.join(RAW_DIR, "edges.csv")

    with open(nodes_path, "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["id", "country"])
        for n in nodes:
            writer.writerow([n, random.choice(COUNTRIES)])

    with open(edges_path, "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["src", "dst"])
        for s, d in edges:
            writer.writerow([s, d])

    print(f"Wrote {len(nodes):,} nodes -> {nodes_path}")
    print(f"Wrote {len(edges):,} edges -> {edges_path}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--sample-frac", type=float, default=1.0,
                         help="Fraction of nodes to keep (0-1]. Default 1.0 = full graph.")
    args = parser.parse_args()

    download()
    all_nodes, all_edges = parse_edges()
    print(f"Full graph: {len(all_nodes):,} nodes, {len(all_edges):,} edges")

    nodes, edges = sample(all_nodes, all_edges, args.sample_frac)
    if args.sample_frac < 1.0:
        print(f"Sampled to {args.sample_frac:.0%}: {len(nodes):,} nodes, {len(edges):,} edges")

    write_csvs(nodes, edges)
