from io import BytesIO
from pathlib import Path
from typing import Final
import unittest
from zipfile import ZipFile

from teddypath.package import ENTRY, app_file, package, source_files


ROOT: Final = Path(__file__).resolve().parents[1]


class PackageTests(unittest.TestCase):
    def setUp(self) -> None:
        self.files = source_files(ROOT)

    def test_unreferenced_python_is_not_distributed(self) -> None:
        # Arrange
        self.files["teddypath/library/spare.py"] = b"raise RuntimeError()"

        # Act
        archive = package(self.files, "")

        # Assert
        with ZipFile(BytesIO(archive)) as built:
            self.assertNotIn("teddypath/library/spare.py", built.namelist())

    def test_static_analysis_finds_imported_submodules_without_running_them(self) -> None:
        # Arrange
        self.files[ENTRY] += b"\nfrom teddypath.shared import extra\n"
        self.files["teddypath/shared/extra.py"] = b"from . import other\nraise RuntimeError()"
        self.files["teddypath/shared/other.py"] = b"raise RuntimeError()"

        # Act
        archive = package(self.files, "")

        # Assert
        with ZipFile(BytesIO(archive)) as built:
            self.assertIn("teddypath/shared/extra.py", built.namelist())
            self.assertIn("teddypath/shared/other.py", built.namelist())

    def test_missing_import_prevents_build(self) -> None:
        # Arrange
        del self.files["teddypath/editor/window.py"]

        # Act
        with self.assertRaises(ValueError) as failure:
            package(self.files, "")

        # Assert
        self.assertIn("teddypath/editor/window", str(failure.exception))

    def test_missing_package_member_prevents_build(self) -> None:
        # Arrange
        self.files[ENTRY] += b"\nfrom teddypath.shared import storage\n"

        # Act
        with self.assertRaises(ValueError) as failure:
            package(self.files, "")

        # Assert
        self.assertIn("teddypath.shared.storage", str(failure.exception))

    def test_package_members_can_be_declared_by_the_initializer(self) -> None:
        # Arrange
        self.files[ENTRY] += b"\nfrom teddypath.shared import storage\n"
        self.files["teddypath/shared/__init__.py"] += b"\nfrom .files import write_json as storage\n"

        # Act
        archive = package(self.files, "")

        # Assert
        with ZipFile(BytesIO(archive)) as built:
            self.assertIn("teddypath/shared/files.py", built.namelist())

    def test_unavailable_dependency_prevents_build(self) -> None:
        # Arrange
        self.files[ENTRY] += b"\nimport unavailable_dependency\n"

        # Act
        with self.assertRaises(ValueError) as failure:
            package(self.files, "")

        # Assert
        self.assertIn("unavailable_dependency", str(failure.exception))

    def test_invalid_module_scope_prevents_build(self) -> None:
        # Arrange
        self.files[ENTRY] = b"return 1\n"

        # Act
        with self.assertRaises(SyntaxError) as failure:
            package(self.files, "")

        # Assert
        self.assertEqual(failure.exception.filename, ENTRY)

    def test_regular_workflows_cannot_depend_on_the_source_only_demo(self) -> None:
        # Arrange
        self.files["teddypath/runner.py"] += b"\nfrom examples.demo.demo import Demo\n"

        # Act
        with self.assertRaises(ValueError) as failure:
            package(self.files, "")

        # Assert
        self.assertIn("examples.demo.demo", str(failure.exception))

    def test_only_production_paths_can_be_selected(self) -> None:
        # Arrange
        excluded = [
            "README.md", "AGENTS.md", "skill.json", "tests/test_app.py", "lint.py", "lint_rules/roles.py",
            "teddypath/library/docs/private.py", "teddypath/author/test_example.py",
            "teddypath/editor/benchmarks/sample.py", "teddypath/updates/vendor/remote.py",
            "teddypath/library/../../../credentials.py", "teddypath/editor//window.py",
            "teddypath/editor/sidecar.dll", "teddypath/library/__pycache__/session.pyc",
        ]

        # Act
        selected = list(filter(app_file, excluded))

        # Assert
        self.assertEqual(selected, [])

    def test_archive_cannot_request_a_parent_path(self) -> None:
        # Arrange
        self.files["teddypath/author/../../outside.py"] = b"pass"

        # Act
        with self.assertRaises(ValueError) as failure:
            package(self.files, "")

        # Assert
        self.assertIn("Unexpected application file", str(failure.exception))
