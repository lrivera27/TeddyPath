"""Local skill authoring from a checkout."""
import sys

from .author.command import AuthorCommand
from .shared.files import use_utf8_for_output


if __name__ == "__main__":
    use_utf8_for_output()
    raise SystemExit(AuthorCommand.create().run(sys.argv[1:]))
