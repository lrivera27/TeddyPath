"""Only accept a nonnegative total expressed in cents."""
import sys
from typing import Final


total: Final = sys.stdin.read()
if not total.isascii() or not total.isdecimal():
    sys.exit("The total must be a nonnegative number of cents.")
