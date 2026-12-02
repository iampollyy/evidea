import csv
from dataclasses import dataclass
from pathlib import Path

DATA = Path(__file__).resolve().parents[2] / "data"


@dataclass(frozen=True)
class Panel:
    code: str
    name: str
    category: str
    category_name: str


@dataclass(frozen=True)
class LabMapping:
    itemid: str
    mimic_label: str
    mimic_unit: str
    code: str
    name: str
    panel: str
    unit: str


def load_panels(path: Path = DATA / "reference" / "lab_panels.csv") -> dict[str, Panel]:
    with path.open(encoding="utf-8") as handle:
        return {
            row["panel"]: Panel(row["panel"], row["panel_name"], row["category"], row["category_name"])
            for row in csv.DictReader(handle)
        }


def load_mapping(path: Path = DATA / "mimic" / "lab_mapping.csv") -> list[LabMapping]:
    with path.open(encoding="utf-8") as handle:
        return [LabMapping(**row) for row in csv.DictReader(handle)]


def validate(mapping: list[LabMapping], panels: dict[str, Panel]) -> list[str]:
    errors = []
    for field in ("itemid", "code"):
        values = [getattr(m, field) for m in mapping]
        errors += [f"duplicate {field} {v}" for v in sorted(set(values)) if values.count(v) > 1]
    errors += [f"{m.code}: unknown panel {m.panel}" for m in mapping if m.panel not in panels]
    errors += [f"{m.code}: code longer than 50 characters" for m in mapping if len(m.code) > 50]
    errors += [f"{m.code}: unit longer than 30 characters" for m in mapping if len(m.unit) > 30]
    return errors
