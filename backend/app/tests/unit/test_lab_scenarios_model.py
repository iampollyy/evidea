import json
import math
import os
import re
from datetime import UTC, datetime
from pathlib import Path
from random import Random

import numpy as np
import pytest

from evidea.modules.lab_orders.simulator import DISEASES, HEALTHY, Scenario, draw
from evidea.modules.predictions.trained import TrainedModel, feature_row

MODEL_PATH = Path(
    os.environ.get(
        "EVIDEA_TEST_MODEL_PATH",
        Path(__file__).resolve().parents[4] / "ml" / "artifacts" / "evidea_model.joblib",
    )
)
DRAWS = 40
PATIENTS = (("male", 30), ("female", 30), ("male", 65), ("female", 65))
OLDER_PATIENTS = (("male", 58), ("female", 58), ("male", 75), ("female", 75))
NOT_RECOGNISED = {"behcet-disease"}

pytestmark = pytest.mark.skipif(
    not MODEL_PATH.exists(), reason=f"trained model not found at {MODEL_PATH}"
)


@pytest.fixture(scope="module")
def model() -> TrainedModel:
    try:
        return TrainedModel(MODEL_PATH)
    except RuntimeError as error:
        pytest.skip(str(error))


@pytest.fixture(scope="module")
def alert_thresholds() -> dict[str, float]:
    sql = MODEL_PATH.with_name("register_model.sql").read_text(encoding="utf-8")
    match = re.search(r"'(\{\"split\".*?\})'", sql)
    assert match, "register_model.sql has no eval_metrics"
    thresholds: dict[str, float] = json.loads(match.group(1))["alert_thresholds"]
    return thresholds


def scores(model: TrainedModel, scenario: Scenario) -> tuple[list[str], np.ndarray]:
    patients = OLDER_PATIENTS if scenario.min_age else PATIENTS
    collected_at = datetime.now(UTC).isoformat()
    rows = []
    for index in range(DRAWS):
        sex, age = patients[index % len(patients)]
        values = draw(Random(f"{scenario.code}:{index}"), scenario, sex)
        labs = [
            {"code": code, "unit": model.units.get(code, ""), "value": value}
            | {"collected_at": collected_at}
            for code, value in values.items()
            if not isinstance(value, bool)
        ]
        snapshot = {"lab_input": labs, "demographics": {"age_years": age, "sex": sex}}
        rows.append(feature_row(snapshot, model.features, model.units))
    features = np.vstack(rows)
    codes = list(model.models)
    log_odds = np.column_stack(
        [
            model.calibration[code][0] * model.models[code].decision_function(features)
            + model.calibration[code][1]
            for code in codes
        ]
    )
    return codes, 1 / (1 + np.exp(-log_odds))


def above(codes: list[str], probabilities: np.ndarray, thresholds: dict[str, float]) -> np.ndarray:
    limits = np.array([thresholds.get(code, math.inf) for code in codes])
    result: np.ndarray = probabilities >= limits
    return result


def rank_of(codes: list[str], probabilities: np.ndarray, orpha_code: str) -> np.ndarray:
    column = codes.index(orpha_code)
    result: np.ndarray = (probabilities > probabilities[:, [column]]).sum(axis=1) + 1
    return result


def test_healthy_patients_rarely_raise_an_alert(
    model: TrainedModel, alert_thresholds: dict[str, float]
) -> None:
    codes, probabilities = scores(model, HEALTHY)

    assert above(codes, probabilities, alert_thresholds).any(axis=1).mean() <= 0.05


@pytest.mark.parametrize(
    "scenario",
    [scenario for scenario in DISEASES if scenario.group == "strong"],
    ids=lambda scenario: scenario.code,
)
def test_strong_diseases_rank_first_and_raise_an_alert(
    model: TrainedModel, alert_thresholds: dict[str, float], scenario: Scenario
) -> None:
    assert scenario.orpha_code is not None
    assert scenario.orpha_code in alert_thresholds
    codes, probabilities = scores(model, scenario)
    column = codes.index(scenario.orpha_code)

    assert (rank_of(codes, probabilities, scenario.orpha_code) == 1).mean() >= 0.9
    assert above(codes, probabilities, alert_thresholds)[:, column].mean() >= 0.9


@pytest.mark.parametrize(
    "scenario",
    [s for s in DISEASES if s.group == "weak" and s.code not in NOT_RECOGNISED],
    ids=lambda scenario: scenario.code,
)
def test_weak_diseases_reach_the_top_five(
    model: TrainedModel, alert_thresholds: dict[str, float], scenario: Scenario
) -> None:
    assert scenario.orpha_code is not None
    assert scenario.orpha_code not in alert_thresholds
    codes, probabilities = scores(model, scenario)

    assert (rank_of(codes, probabilities, scenario.orpha_code) <= 5).mean() >= 0.8


def test_weak_scenarios_are_the_diseases_without_an_alert_threshold(
    alert_thresholds: dict[str, float],
) -> None:
    weak = {s.orpha_code for s in DISEASES if s.group == "weak"}

    assert weak.isdisjoint(alert_thresholds)
    assert {s.orpha_code for s in DISEASES} - weak == set(alert_thresholds)
