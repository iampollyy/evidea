import math
from pathlib import Path
from uuid import uuid4

import joblib
import numpy as np
import pytest
import sklearn
from sklearn.ensemble import HistGradientBoostingClassifier

from evidea.modules.predictions.inference import Candidate, LabFeature, build_input_snapshot
from evidea.modules.predictions.trained import TrainedModel, feature_row, window_series

UNITS = {"HGB": "g/dL", "INR": ""}
FEATURES = ["gender_male", "age", *(f"HGB_{s}" for s in ("first", "last", "min", "max"))]


def lab(code: str, value: object, day: int, unit: str | None = "g/dL") -> LabFeature:
    return LabFeature(code, code, unit, value, f"2026-11-{day:02d}T08:00:00+00:00")  # type: ignore[arg-type]


def snapshot(labs: list[LabFeature], sex: str = "male") -> dict[str, object]:
    return build_input_snapshot(
        anamnesis={}, vital_signs=None, lab_features=labs, age_years=40, sex=sex
    )


def test_window_keeps_seven_days_before_the_latest_lab() -> None:
    labs = [lab("HGB", 15.0, 1), lab("HGB", 12.0, 20), lab("HGB", 9.5, 23), lab("HGB", 11.0, 27)]
    assert window_series(snapshot(labs)["lab_input"], UNITS) == {"HGB": [12.0, 9.5, 11.0]}


def test_window_skips_unknown_codes_wrong_units_and_non_numeric_values() -> None:
    labs = [
        lab("CK", 900, 27, "U/L"),
        lab("HGB", 140, 27, "g/L"),
        lab("HGB", True, 27),
        lab("HGB", "low", 27),
        lab("INR", 1.4, 26, None),
    ]
    assert window_series(snapshot(labs)["lab_input"], UNITS) == {"INR": [1.4]}
    assert window_series("not a list", UNITS) == {}


def test_feature_row_uses_first_last_min_max_and_demographics() -> None:
    labs = [lab("HGB", 12.0, 20), lab("HGB", 9.5, 23), lab("HGB", 11.0, 27)]
    row = feature_row(snapshot(labs), FEATURES, UNITS)
    assert row.tolist() == [[1.0, 40.0, 12.0, 11.0, 9.5, 12.0]]


def test_feature_row_leaves_missing_values_empty() -> None:
    row = feature_row(snapshot([], sex="unknown"), FEATURES, UNITS)[0]
    assert math.isnan(row[0])
    assert row[1] == 40.0
    assert all(math.isnan(value) for value in row[2:])


@pytest.fixture
def artifact(tmp_path: Path) -> Path:
    rng = np.random.default_rng(0)
    x = np.column_stack(
        [
            rng.integers(0, 2, 200),
            rng.uniform(20, 80, 200),
            *(rng.uniform(8, 17, 200) for _ in range(4)),
        ]
    )
    low = (x[:, 4] < 11).astype(int)
    models = {
        "ORPHA:1": HistGradientBoostingClassifier(max_iter=20).fit(x, low),
        "ORPHA:2": HistGradientBoostingClassifier(max_iter=20).fit(x, 1 - low),
    }
    path = tmp_path / "model.joblib"
    joblib.dump(
        {
            "name": "test",
            "version": "0.0.1",
            "sklearn": sklearn.__version__,
            "features": FEATURES,
            "units": UNITS,
            "models": models,
        },
        path,
    )
    return path


def test_trained_model_ranks_known_candidates(artifact: Path) -> None:
    model = TrainedModel(artifact, top_k=5)
    candidates = [Candidate(uuid4(), code, code) for code in ("ORPHA:1", "ORPHA:2", "ORPHA:9")]
    data = snapshot([lab("HGB", 9.0, 27)])
    assert model.supports(data)
    results = model.predict(data, candidates)
    assert [r.disease_id for r in results] == [candidates[0].disease_id, candidates[1].disease_id]
    assert results[0].score > results[1].score
    assert all(0 <= r.score <= 1 for r in results)


def test_trained_model_needs_a_lab_in_the_window(artifact: Path) -> None:
    model = TrainedModel(artifact)
    assert not model.supports(snapshot([lab("CK", 900, 27, "U/L")]))


def test_trained_model_rejects_another_sklearn_version(artifact: Path) -> None:
    data = joblib.load(artifact)
    data["sklearn"] = "0.0.0"
    joblib.dump(data, artifact)
    with pytest.raises(RuntimeError, match="scikit-learn"):
        TrainedModel(artifact)
