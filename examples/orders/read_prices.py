"""Read an order file that may be unavailable in an offline test."""
from pathlib import Path
import sys


def main() -> None:
    try:
        prices = Path(sys.argv[1]).read_text(encoding="utf-8")
    except (OSError, UnicodeError) as error:
        sys.exit(str(error))
    print(prices, end="")


if __name__ == "__main__":
    main()
