import csv
import gzip
from collections.abc import Iterator
from pathlib import Path


def table_path(root: Path, name: str) -> Path:
    for candidate in (
        root / f"{name}.csv.gz",
        root / f"{name}.csv" / f"{name}.csv",
        root / f"{name}.csv",
    ):
        if candidate.is_file():
            return candidate
    raise FileNotFoundError(f"{name}.csv not found in {root}")


def read_table(root: Path, name: str) -> Iterator[dict[str, str]]:
    path = table_path(root, name)
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rt", encoding="utf-8", newline="") as handle:
        yield from csv.DictReader(handle)
