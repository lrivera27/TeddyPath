import csv
import json
import sys
from typing import TypedDict


class StepInput(TypedDict):
    csv: str
    result: dict[str, int | list[str]]


def main() -> None:
    state: StepInput = json.load(sys.stdin)
    seen: set[str] = set()
    repeated: set[str] = set()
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


if __name__ == "__main__":
    main()
