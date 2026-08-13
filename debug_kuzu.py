"""
Quick diagnostic — runs one 1-hop query directly against Kuzu and prints
the FULL error, instead of the benchmark harness's silent error counting.

Run:  python debug_kuzu.py
"""
import os
from dotenv import load_dotenv
from adapters.kuzu_adapter import KuzuAdapter

load_dotenv()

adapter = KuzuAdapter(os.environ.get("KUZU_DB_PATH", "./kuzu_data"))
adapter.connect()

print("Trying a 1-hop query...")
try:
    result = adapter.query_1hop(1)
    print("SUCCESS:", result[:5])
except Exception as e:
    print("FAILED WITH:")
    print(type(e).__name__, "-", str(e))