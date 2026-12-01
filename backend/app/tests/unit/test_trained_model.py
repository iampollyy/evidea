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
            "calibration": {"ORPHA:1": (0.5, -2.0), "ORPHA:2": (0.8, -1.0)},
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


def test_explanation_adds_up_to_the_model_output(artifact: Path) -> None:
    model = TrainedModel(artifact)
    candidate = Candidate(uuid4(), "ORPHA:1", "Low hemoglobin disease")
    data = snapshot([lab("HGB", 12.5, 21), lab("HGB", 9.0, 27), lab("CK", 900, 27, "U/L")])
    [result] = model.predict(data, [candidate])
    [explanation] = result.explanations
    assert explanation.method == "shap"
    [hgb] = explanation.data["labFeatures"]
    assert hgb == {"analyte": "HGB", "value": 9.0, "unit": "g/dL", "shapValue": hgb["shapValue"]}
    tokens = [f["token"] for f in explanation.data["textFeatures"]]
    assert tokens == ["Age 40", "Sex male"]
    total = explanation.data["baseValue"] + sum(
        f["shapValue"] for f in [hgb, *explanation.data["textFeatures"]]
    )
    log_odds = math.log(result.score / (1 - result.score))
    assert total == pytest.approx(log_odds, abs=1e-3)
    assert explanation.data["missingLabsShapValue"] == pytest.approx(0, abs=1e-3)
    assert explanation.summary is not None
    assert "Low hemoglobin disease" in explanation.summary


def test_missing_labs_contribution_completes_the_sum(artifact: Path) -> None:
    model = TrainedModel(artifact)
    candidate = Candidate(uuid4(), "ORPHA:1", "Low hemoglobin disease")
    [result] = model.predict(snapshot([lab("INR", 1.1, 27, None)]), [candidate])
    data = result.explanations[0].data
    assert data["labFeatures"] == [{"analyte": "INR", "value": 1.1, "unit": None, "shapValue": 0.0}]
    total = (
        data["baseValue"]
        + data["missingLabsShapValue"]
        + sum(f["shapValue"] for f in data["textFeatures"])
    )
    assert total == pytest.approx(math.log(result.score / (1 - result.score)), abs=1e-3)


def test_explanation_shows_lowering_values_and_leaves_them_out_of_the_summary(
    artifact: Path,
) -> None:
    model = TrainedModel(artifact)
    candidate = Candidate(uuid4(), "ORPHA:1", "Low hemoglobin disease")
    [result] = model.predict(snapshot([lab("HGB", 16.5, 27)]), [candidate])
    [explanation] = result.explanations
    assert explanation.data["labFeatures"][0]["shapValue"] < 0
    assert explanation.summary is not None
    assert "HGB" not in explanation.summary


def test_score_is_calibrated_with_the_stored_platt_parameters(artifact: Path) -> None:
    model = TrainedModel(artifact)
    candidate = Candidate(uuid4(), "ORPHA:2", "High hemoglobin disease")
    data = snapshot([lab("HGB", 15.0, 27)])
    [result] = model.predict(data, [candidate])
    raw = model.models["ORPHA:2"].decision_function(feature_row(data, FEATURES, UNITS))[0]
    assert result.score == pytest.approx(1 / (1 + math.exp(-(0.8 * raw - 1.0))), abs=1e-6)


def test_trained_model_needs_a_lab_in_the_window(artifact: Path) -> None:
    model = TrainedModel(artifact)
    assert not model.supports(snapshot([lab("CK", 900, 27, "U/L")]))


def test_trained_model_rejects_another_sklearn_version(artifact: Path) -> None:
    data = joblib.load(artifact)
    data["sklearn"] = "0.0.0"
    joblib.dump(data, artifact)
    with pytest.raises(RuntimeError, match="scikit-learn"):
        TrainedModel(artifact)
