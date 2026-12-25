import csv
import json
from pathlib import Path
import sys
from typing import NotRequired, TypedDict


class StepInput(TypedDict):
    csv: NotRequired[str]


def main() -> None:
    state: StepInput = json.load(sys.stdin)
    path = Path(state.get("csv", ""))
    if not path.is_file():
        sys.exit("No CSV supplied. Choose an orders CSV and retry.")
    with path.open(encoding="utf-8-sig", newline="") as source:
        reader = csv.DictReader(source)
        if (reader.fieldnames or []).count("order_id") != 1:
            sys.exit("Expected one order_id column.")
        for row in reader:
            if not (row.get("order_id") or "").strip():
                sys.exit(f"Missing order_id on line {reader.line_num}.")


if __name__ == "__main__":
    main()
