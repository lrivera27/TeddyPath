import csv
import json
import sys

state = json.load(sys.stdin)
seen = set()
repeated = set()
extra = total = 0
with open(state["csv"], encoding="utf-8-sig", newline="") as source:
    for row in csv.DictReader(source):
        key = row["order_id"].strip()
        total += 1
        if key in seen:
            repeated.add(key)
            extra += 1
        seen.add(key)
if state["result"] != {"rows": total, "extra_rows": extra, "repeated_ids": sorted(repeated)}:
    sys.exit("The report disagrees with the source CSV.")
