import csv
from dataclasses import dataclass
from pathlib import Path

import numpy as np

META = ("subject_id", "hadm_id", "labels", "sources", "admission_icd10", "gender", "age")


@dataclass
class Dataset:
    subjects: list[str]
    labels: list[set[str]]
    icd10: np.ndarray
    features: list[str]
    x: np.ndarray


def to_float(value: str) -> float:
    return float(value) if value else np.nan


def load_features(path: Path) -> Dataset:
    with path.open(encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        lab_columns = [name for name in reader.fieldnames or [] if name not in META]
        rows = list(reader)
    features = ["gender_male", "age", *lab_columns]
    x = np.array(
        [
            [1.0 if row["gender"] == "M" else 0.0, to_float(row["age"])]
            + [to_float(row[name]) for name in lab_columns]
            for row in rows
        ],
        dtype=np.float64,
    )
    return Dataset(
        subjects=[row["subject_id"] for row in rows],
        labels=[set(filter(None, row["labels"].split("|"))) for row in rows],
        icd10=np.array([row["admission_icd10"] == "1" for row in rows]),
        features=features,
        x=x,
    )
