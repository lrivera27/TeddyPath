"""One portable app format for local builds and verified Git snapshots."""
import ast
from importlib.util import resolve_name
from io import BytesIO
from pathlib import Path, PurePosixPath
import symtable
import sys
from typing import Final, Iterator
from zipfile import ZIP_DEFLATED, ZipFile

from .shared.files import linked
from .shared.python_source import checked_module


ENTRY: Final = "TeddyPath.pyw"
PACKAGE: Final = "teddypath"
MAX_APP_BYTES: Final = 16 * 1024 * 1024
ASSETS: Final = {
    "index.html", "app.css", "app.js", "icon.png", "board.js",
    "history.js", "updates.js", "files.css", "files.js",
}
REQUIRED: Final = {ENTRY, *(f"{PACKAGE}/{name}" for name in ASSETS | {
    "__init__.py", "__main__.py", "package.py", "runner.py",
})}
# Previous installations are identified from their original, flat Git trees
FLAT_MODULES: Final = {
    "author", "definition", "editor", "history", "library", "releases", "skills", "updates", "window",
}
FEATURES: Final = {"author", "editor", "library", "shared", "skills", "updates"}
EXCLUDED: Final = {"tests", "docs", "benchmarks", "examples", "__pycache__", "vendor", "lint_rules"}


def app_file(name: str) -> bool:
    if name == ENTRY:
        return True

    path = PurePosixPath(name)
    if path.as_posix() != name or len(path.parts) < 2 or path.parts[0] != PACKAGE:
        return False
    if len(path.parts) == 2:
        return name in REQUIRED or path.name == "contracts.py" or (
            path.suffix == ".py" and path.stem in FLAT_MODULES
        )
    if path.parts[1] not in FEATURES or path.suffix != ".py" or not path.stem.isidentifier():
        return False
    if path.stem.startswith(("test_", "benchmark_", "lint")) or path.stem.endswith(("_test", "_benchmark")):
        return False

    return all(part.isidentifier() and part not in EXCLUDED for part in path.parts[2:-1])


def _sources(directory: Path) -> Iterator[Path]:
    for path in sorted(directory.iterdir()):
        if linked(path) or path.name in EXCLUDED:
            continue
        if path.is_file():
            yield path
            continue
        if path.is_dir() and (path / "__init__.py").is_file():
            yield from _sources(path)


def source_files(root: Path) -> dict[str, bytes]:
    if linked(root / ENTRY) or linked(root / PACKAGE):
        raise ValueError("Expected a local entry point and application directory.")

    files = {ENTRY: (root / ENTRY).read_bytes()}
    for path in _sources(root / PACKAGE):
        name = path.relative_to(root).as_posix()
        if app_file(name):
            files[name] = path.read_bytes()

    return files


def _check_modules(files: dict[str, bytes], *, flat: bool) -> None:
    if not REQUIRED.issubset(files) or sum(map(len, files.values())) > MAX_APP_BYTES:
        raise ValueError("Missing or oversized application files.")
    if not all(map(app_file, files)):
        raise ValueError("Unexpected application file.")

    legacy = {f"{PACKAGE}/{module}.py" for module in FLAT_MODULES}
    if not flat and legacy.intersection(files):
        raise ValueError("Cannot mix flat application modules with feature packages.")

    current = {f"{PACKAGE}/{feature}/__init__.py" for feature in FEATURES}
    current.add(f"{PACKAGE}/contracts.py")
    expected = legacy if flat else current

    if not expected.issubset(files):
        raise ValueError("Missing application modules.")


def _imports(name: str, files: dict[str, bytes]) -> Iterator[str]:
    # Resolve module names as data. Never import code from a proposed update.
    tree = checked_module(files[name].decode("utf-8"), name)
    parent = ".".join(PurePosixPath(name).parts[:-1])
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            yield from (item.name for item in node.names)
            continue
        if not isinstance(node, ast.ImportFrom):
            continue

        reference = "." * node.level + (node.module or "")
        try:
            module = resolve_name(reference, parent)
        except ImportError as error:
            raise ValueError(f"Invalid local import in {name}.") from error

        yield module
        initializer = module.replace(".", "/") + "/__init__.py"
        if initializer not in files:
            continue

        # A package can expose an imported child or a name bound by its initializer.
        symbols = symtable.symtable(files[initializer].decode("utf-8"), initializer, "exec")
        for item in node.names:
            if item.name == "*":
                continue
            child = f"{module}.{item.name}"
            base = child.replace(".", "/")
            if f"{base}.py" in files or f"{base}/__init__.py" in files:
                yield child
                continue

            if not _declared(symbols, item.name):
                raise ValueError(f"Missing application import in {name}: {child}")


def _declared(symbols: symtable.SymbolTable, name: str) -> bool:
    if name not in symbols.get_identifiers():
        return False

    symbol = symbols.lookup(name)
    return symbol.is_assigned() or symbol.is_imported()


def _dependencies(name: str, files: dict[str, bytes]) -> Iterator[str]:
    for module in _imports(name, files):
        root = module.partition(".")[0]
        if root in sys.stdlib_module_names:
            continue
        # This optional demo is only reachable from the source checkout
        if module == "examples.demo.demo" and name in {ENTRY, "teddypath/editor/command.py"}:
            continue
        if root != PACKAGE:
            raise ValueError(f"Unsupported application dependency in {name}: {module}")

        parts = module.split(".")
        for end in range(1, len(parts)):
            yield "/".join(parts[:end]) + "/__init__.py"

        base = "/".join(parts)
        yield base + ".py" if base + ".py" in files else base + "/__init__.py"


def _production_files(files: dict[str, bytes]) -> set[str]:
    selected: set[str] = set()
    pending = set(REQUIRED)
    while pending:
        name = pending.pop()
        if name not in files:
            raise ValueError(f"Missing application file: {name}")

        selected.add(name)
        if name.endswith((".pyw", ".py")):
            dependencies = _dependencies(name, files)
            pending.update(dep for dep in dependencies if dep not in selected)

    return selected


def package(files: dict[str, bytes], revision: str) -> bytes:
    flat = all(name.count("/") <= 1 for name in files)
    _check_modules(files, flat=flat)
    selected = _production_files(files)
    if flat:
        # Old builds shipped every flat module, including unused ones. Compare exact membership.
        for name in files.keys() - selected:
            checked_module(files[name].decode("utf-8"), name)
        selected = set(files)
    output = BytesIO()
    with ZipFile(output, "w", compression=ZIP_DEFLATED) as archive:
        archive.comment = revision.encode("ascii")
        for name in sorted(selected):
            data = files[name]
            if not name.endswith(".png"):
                data = data.replace(b"\r\n", b"\n")
            archive.writestr("__main__.py" if name == ENTRY else name, data)
    return output.getvalue()
