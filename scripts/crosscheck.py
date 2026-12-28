"""Compare our SQL with the pm4py library on a real, public event log.

pip install -e ".[crosscheck]" && python scripts/crosscheck.py
"""

import sys
import tempfile
import urllib.request
from collections import Counter
from pathlib import Path

import pandas as pd
import pm4py

from process_archaeologist import analysis
from process_archaeologist.db import connect, create_schema
from process_archaeologist.importer import Columns, read_csv, store

URL = (
    "https://raw.githubusercontent.com/process-intelligence-solutions/pm4py/release"
    "/tests/input_data/receipt.csv"
)

path = Path(tempfile.gettempdir()) / "receipt.csv"
if not path.exists():
    with urllib.request.urlopen(URL, timeout=60) as response:
        path.write_bytes(response.read())

columns = Columns("case:concept:name", "concept:name", "time:timestamp", "org:resource")
with connect() as conn:
    create_schema(conn)
    with path.open(encoding="utf-8", newline="") as file:
        log_id = store(conn, "receipt.csv", read_csv(file, columns))
    ours_edges = {(e["source"], e["target"]): e["count"] for e in analysis.edges(conn, log_id)}
    ours_variants = {
        tuple(v["path"]): v["cases"] for v in analysis.variants(conn, log_id, limit=100_000)
    }
    print(analysis.summary(conn, log_id))

frame = pd.read_csv(path)
frame["time:timestamp"] = pd.to_datetime(frame["time:timestamp"], utc=True, format="ISO8601")
frame = pm4py.format_dataframe(frame)
theirs_edges = dict(pm4py.discover_dfg(frame)[0])
theirs_variants = {}
for path_, cases in pm4py.get_variants(frame).items():
    theirs_variants[tuple(path_)] = cases if isinstance(cases, int) else len(cases)

same_edges = ours_edges == {k: int(v) for k, v in theirs_edges.items()}
same_variants = ours_variants == theirs_variants
print(f"Steps between activities: {len(ours_edges)} distinct, identical to pm4py: {same_edges}")
print(f"Variants: {len(ours_variants)} distinct, identical to pm4py: {same_variants}")
if not same_edges:
    print(Counter(ours_edges) - Counter(theirs_edges))
sys.exit(0 if same_edges and same_variants else 1)
