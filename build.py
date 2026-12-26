"""Bundle the editor using only Python's standard library."""
from pathlib import Path
import sys
from zipfile import ZipFile


def main() -> None:
    root = Path(__file__).resolve().parent
    output = Path(sys.argv[1]) if len(sys.argv) == 2 else root / "dist" / "TeddyPath.pyzw"
    output.parent.mkdir(exist_ok=True)
    with ZipFile(output, "w") as archive:
        archive.write(root / "TeddyPath.pyw", "__main__.py")
        for path in sorted((root / "teddypath").iterdir()):
            if path.name == "icon.png" or path.suffix in {".py", ".html", ".css", ".js"}:
                archive.write(path, path.relative_to(root).as_posix())
    print(output)


if __name__ == "__main__":
    main()
