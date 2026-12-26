"""Local skill authoring from a checkout."""
import sys

from .author import run


if __name__ == "__main__":
    raise SystemExit(run(sys.argv[1:]))
