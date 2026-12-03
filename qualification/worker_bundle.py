"""Build the local worker import archive from an explicit package allowlist."""

from argparse import ArgumentParser
from pathlib import Path
from zipfile import ZipFile, ZipInfo

PACKAGES = ("contracts", "sdk", "worker", "workflows")


def build(destination: Path) -> None:
    root = Path(__file__).resolve().parents[1] / "src"
    package = root / "eva_force"
    allowed = [package / "__init__.py", package / "py.typed"]
    for name in PACKAGES:
        allowed.extend((package / name).rglob("*.py"))
    with ZipFile(destination, "x") as archive:
        for path in sorted(allowed):
            # Stable archive independent of checkout timestamps and machine permissions.
            archive.writestr(ZipInfo(path.relative_to(root).as_posix()), path.read_bytes())


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path, help="new ZIP path")
    build(parser.parse_args().destination)
