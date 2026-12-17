from collections.abc import Iterable, Mapping, Sequence
from pathlib import Path

import numpy as np

from evidea_ml.mimic import read_table

VITALS = {
    "temperature": "triage_temp_c",
    "heartrate": "triage_heart_rate",
    "resprate": "triage_resp_rate",
    "o2sat": "triage_spo2",
    "sbp": "triage_sbp",
    "dbp": "triage_dbp",
}
RANGES = {
    "temperature": (25.0, 45.0),
    "heartrate": (10.0, 300.0),
    "resprate": (1.0, 120.0),
    "o2sat": (0.0, 100.0),
    "sbp": (20.0, 300.0),
    "dbp": (20.0, 300.0),
}
FAHRENHEIT = (77.0, 113.0)


def parse(value: str) -> float:
    try:
        return float(value)
    except ValueError:
        return np.nan


def to_celsius(value: float) -> float:
    if FAHRENHEIT[0] <= value <= FAHRENHEIT[1]:
        return (value - 32.0) * 5.0 / 9.0
    return value


def clean_vitals(row: Mapping[str, str]) -> list[float]:
    values = []
    for name in VITALS:
        value = parse(row.get(name, "").strip())
        if name == "temperature":
            value = to_celsius(value)
        low, high = RANGES[name]
        values.append(value if low <= value <= high else np.nan)
    return values


def latest_stays(stays: Iterable[Mapping[str, str]], hadm_ids: set[str]) -> dict[str, str]:
    latest: dict[str, tuple[str, str]] = {}
    for stay in stays:
        hadm = stay["hadm_id"]
        if hadm in hadm_ids and (hadm not in latest or stay["intime"] > latest[hadm][0]):
            latest[hadm] = (stay["intime"], stay["stay_id"])
    return {hadm: stay_id for hadm, (_, stay_id) in latest.items()}


def triage_matrix(
    hadm_ids: Sequence[str],
    stays: Iterable[Mapping[str, str]],
    triage: Iterable[Mapping[str, str]],
) -> tuple[np.ndarray, np.ndarray]:
    stay_of = latest_stays(stays, set(hadm_ids))
    wanted = set(stay_of.values())
    vitals = {row["stay_id"]: clean_vitals(row) for row in triage if row["stay_id"] in wanted}
    empty = [np.nan] * len(VITALS)
    x = np.array([vitals.get(stay_of.get(hadm, ""), empty) for hadm in hadm_ids], dtype=float)
    present = np.array([stay_of.get(hadm, "") in vitals for hadm in hadm_ids])
    return x, present


def load_triage(ed_root: Path, hadm_ids: Sequence[str]) -> tuple[np.ndarray, np.ndarray]:
    return triage_matrix(hadm_ids, read_table(ed_root, "edstays"), read_table(ed_root, "triage"))
