from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from teddypath.library import Library


class LocalLibrary(unittest.TestCase):
    def setUp(self) -> None:
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)
        self.root = self.base / "Team skills"
        self.root.mkdir()
        self.location = "folder:" + str(self.root)
        self.profile = self.base / "profile"
        self.library = Library(self.profile)
        self.data: dict[str, object] = {
            "name": "Review", "description": "Test: café",
            "steps": ["Read", {"python": "Count rows"}, "Report"]
        }
