import math
from collections.abc import Mapping, Sequence
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import shap
import sklearn

from evidea.modules.predictions.inference import DISCLAIMER, Candidate, Explanation, ScoredDisease

LAB_WINDOW = timedelta(days=7)
STATS = ("first", "last", "min", "max")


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
            f"{code}_{stat}": value
            for stat, value in zip(
                STATS, (series[0], series[-1], min(series), max(series)), strict=True
            )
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
        self.calibration: dict[str, tuple[float, float]] = artifact["calibration"]
        self.explainers = {code: shap.TreeExplainer(model) for code, model in self.models.items()}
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
                (self.calibrated_score(candidate.orpha_code, row), candidate)
                for candidate in candidates
                if candidate.orpha_code in self.models
            ),
            key=lambda pair: (-pair[0], pair[1].orpha_code),
        )
        return [
            ScoredDisease(
                disease_id=candidate.disease_id,
                score=round(score, 6),
                explanations=[self.explain(snapshot, row, candidate)],
            )
            for score, candidate in scored[: self.top_k]
        ]

    def calibrated_score(self, orpha_code: str, row: np.ndarray) -> float:
        slope, intercept = self.calibration[orpha_code]
        log_odds = slope * float(self.models[orpha_code].decision_function(row)[0]) + intercept
        return 1.0 / (1.0 + math.exp(-log_odds))

    def explain(
        self, snapshot: Mapping[str, Any], row: np.ndarray, candidate: Candidate
    ) -> Explanation:
        explainer = self.explainers[candidate.orpha_code]
        slope, intercept = self.calibration[candidate.orpha_code]
        contributions = dict(zip(self.features, slope * explainer.shap_values(row)[0], strict=True))
        base = slope * float(np.ravel(explainer.expected_value)[0]) + intercept
        series = window_series(snapshot.get("lab_input"), self.units, self.window)
        names = {
            str(item.get("code")): str(item.get("name") or item.get("code"))
            for item in snapshot.get("lab_input") or []
            if isinstance(item, Mapping)
        }
        labs = sorted(
            (
                (
                    names.get(code, code),
                    values[-1],
                    self.units[code] or None,
                    round(sum(float(contributions.get(f"{code}_{s}", 0.0)) for s in STATS), 4),
                )
                for code, values in series.items()
            ),
            key=lambda lab: -abs(lab[3]),
        )
        demographics = snapshot.get("demographics") or {}
        clinical = [
            (label, round(float(contributions[feature]), 4))
            for feature, label in (
                ("age", f"Age {demographics.get('age_years')}"),
                ("gender_male", f"Sex {demographics.get('sex')}"),
            )
            if feature in contributions
        ]
        lab_features = [
            {"analyte": name, "value": value, "unit": unit, "shapValue": contribution}
            for name, value, unit, contribution in labs
        ]
        text_features = [{"token": token, "shapValue": value} for token, value in clinical]
        shown = sum(lab[3] for lab in labs) + sum(value for _, value in clinical)
        missing = round(float(sum(contributions.values())) - shown, 4)
        ranked = sorted([(lab[0], lab[3]) for lab in labs] + clinical, key=lambda f: -f[1])
        raising = [label for label, value in ranked if value > 0][:3]
        summary = (
            f"Largest contributions towards {candidate.name}: {', '.join(raising)}."
            if raising
            else f"No measured value raised the score of {candidate.name}."
        )
        return Explanation(
            method="shap",
            data={
                "labFeatures": lab_features,
                "textFeatures": text_features,
                "baseValue": round(base, 4),
                "missingLabsShapValue": missing,
                "scale": "log-odds",
                "disclaimer": DISCLAIMER,
            },
            summary=summary,
        )
