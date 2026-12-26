"""Bundle the editor using only Python's standard library."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from teddypath.package import package, source_files
from teddypath.releases import build_revision


def main() -> None:
    root = Path(__file__).resolve().parent
    output = Path(sys.argv[1]) if len(sys.argv) == 2 else root / "dist" / "TeddyPath.pyzw"
    output.parent.mkdir(exist_ok=True)
    output.write_bytes(package(source_files(root), build_revision(root)))
    print(output)


if __name__ == "__main__":
    main()
