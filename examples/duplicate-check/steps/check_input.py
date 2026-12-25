import csv
import json
from pathlib import Path
import sys

path = Path(json.load(sys.stdin).get("csv", ""))
if not path.is_file():
    sys.exit("No CSV supplied. Choose an orders CSV and retry.")
with path.open(encoding="utf-8-sig", newline="") as source:
    reader = csv.DictReader(source)
    if (reader.fieldnames or []).count("order_id") != 1:
        sys.exit("Expected one order_id column.")
    for row in reader:
        if not (row.get("order_id") or "").strip():
            sys.exit(f"Missing order_id on line {reader.line_num}.")
