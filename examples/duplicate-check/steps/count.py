from collections import Counter
import csv
import json
import sys
from typing import TypedDict


class StepInput(TypedDict):
    csv: str


def main() -> None:
    state: StepInput = json.load(sys.stdin)
    with open(state["csv"], encoding="utf-8-sig", newline="") as source:
        counts: Counter[str] = Counter(row["order_id"].strip() for row in csv.DictReader(source))
    total = sum(counts.values())
    print(json.dumps({
        "rows": total,
        "extra_rows": total - len(counts),
        "repeated_ids": sorted(key for key, count in counts.items() if count > 1)
    }))


if __name__ == "__main__":
    main()
