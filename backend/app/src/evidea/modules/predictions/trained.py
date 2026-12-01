import math
from collections.abc import Mapping, Sequence
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import sklearn

from evidea.modules.predictions.inference import Candidate, ScoredDisease

LAB_WINDOW = timedelta(days=7)


def _collected_at(value: object) -> datetime | None:
    try:
        moment = datetime.fromisoformat(str(value))
    except ValueError:
        return None
    return moment if moment.tzinfo else moment.replace(tzinfo=UTC)


def window_series(
    lab_input: object, units: Mapping[str, str], window: timedelta = LAB_WINDOW
) -> dict[str, list[float]]:
    readings: list[tuple[datetime, str, float]] = []
    for item in lab_input if isinstance(lab_input, list) else []:
        if not isinstance(item, Mapping):
            continue
        code, value = str(item.get("code")), item.get("value")
        if code not in units or isinstance(value, bool) or not isinstance(value, int | float):
            continue
        collected = _collected_at(item.get("collected_at"))
        if collected is None or not math.isfinite(value) or (item.get("unit") or "") != units[code]:
            continue
        readings.append((collected, code, float(value)))
    if not readings:
        return {}
    start = max(collected for collected, _, _ in readings) - window
    series: dict[str, list[float]] = {}
    for collected, code, value in sorted(readings, key=lambda reading: reading[0]):
        if collected >= start:
            series.setdefault(code, []).append(value)
    return series


def feature_row(
    snapshot: Mapping[str, Any],
    features: Sequence[str],
    units: Mapping[str, str],
    window: timedelta = LAB_WINDOW,
) -> np.ndarray:
    values: dict[str, float] = {}
    for code, series in window_series(snapshot.get("lab_input"), units, window).items():
        values |= {
            f"{code}_first": series[0],
            f"{code}_last": series[-1],
            f"{code}_min": min(series),
            f"{code}_max": max(series),
        }
    demographics = snapshot.get("demographics") or {}
    sex = demographics.get("sex")
    age = demographics.get("age_years")
    values["gender_male"] = {"male": 1.0, "female": 0.0}.get(str(sex), math.nan)
    if isinstance(age, int | float) and not isinstance(age, bool):
        values["age"] = float(age)
    return np.array([[values.get(name, math.nan) for name in features]], dtype=np.float64)


class TrainedModel:
    def __init__(self, path: Path, *, top_k: int = 5, window: timedelta = LAB_WINDOW) -> None:
        artifact = joblib.load(path)
        if artifact["sklearn"] != sklearn.__version__:
            raise RuntimeError(
                f"model {path} was trained with scikit-learn {artifact['sklearn']}, "
                f"installed {sklearn.__version__}"
            )
        self.name: str = artifact["name"]
        self.version: str = artifact["version"]
        self.features: list[str] = artifact["features"]
        self.units: dict[str, str] = artifact["units"]
        self.models: dict[str, Any] = artifact["models"]
        self.top_k = top_k
        self.window = window

    def supports(self, snapshot: Mapping[str, Any]) -> bool:
        return bool(window_series(snapshot.get("lab_input"), self.units, self.window))

    def predict(
        self, snapshot: Mapping[str, Any], candidates: Sequence[Candidate]
    ) -> list[ScoredDisease]:
        row = feature_row(snapshot, self.features, self.units, self.window)
        scored = sorted(
            (
                (float(self.models[candidate.orpha_code].predict_proba(row)[0, 1]), candidate)
                for candidate in candidates
                if candidate.orpha_code in self.models
            ),
            key=lambda pair: (-pair[0], pair[1].orpha_code),
        )
        return [
            ScoredDisease(disease_id=candidate.disease_id, score=round(score, 6))
            for score, candidate in scored[: self.top_k]
        ]
