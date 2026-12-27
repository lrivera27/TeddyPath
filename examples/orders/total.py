"""Total a JSON list of prices in cents."""
import json
import sys


def main() -> None:
    try:
        prices: object = json.loads(sys.argv[1])
    except ValueError:
        sys.exit("Supply a JSON list of prices.")
    if not isinstance(prices, list) or not all(type(price) is int for price in prices):
        sys.exit("Each price must be a whole number of cents.")
    print(sum(prices), end="")


if __name__ == "__main__":
    main()
