from collections import Counter
import csv
import json
import sys

with open(json.load(sys.stdin)["csv"], encoding="utf-8-sig", newline="") as source:
    counts = Counter(row["order_id"].strip() for row in csv.DictReader(source))
total = sum(counts.values())
print(json.dumps({
    "rows": total,
    "extra_rows": total - len(counts),
    "repeated_ids": sorted(key for key, count in counts.items() if count > 1)
}))
