from datetime import UTC, datetime
from typing import Any

import pytest

from evidea.modules.predictions.models import ModelVersion
from evidea.modules.predictions.schemas import alert_thresholds, decision_rules


def model(eval_metrics: dict[str, Any] | None) -> ModelVersion:
    return ModelVersion(
        name="evidea-gbm",
        version="1.0.0",
        artifact_uri="evidea_model.joblib",
        eval_metrics=eval_metrics,
        trained_at=datetime.now(UTC),
    )


@pytest.mark.parametrize(
    "eval_metrics",
    [None, {}, {"alert_thresholds": None}, {"alert_thresholds": [0.1]}],
)
def test_models_without_thresholds_flag_nothing(eval_metrics: dict[str, Any] | None) -> None:
    assert alert_thresholds(model(eval_metrics)) == {}


def test_only_numeric_thresholds_are_used() -> None:
    metrics = {"alert_thresholds": {"ORPHA:1": 0.25, "ORPHA:2": 1, "ORPHA:3": True, "ORPHA:4": "x"}}

    assert alert_thresholds(model(metrics)) == {"ORPHA:1": 0.25, "ORPHA:2": 1.0}


def test_weak_signal_diseases_come_from_the_model_metrics() -> None:
    rules = decision_rules(
        model({"alert_thresholds": {"ORPHA:1": 0.2}, "weak_signal": ["ORPHA:2"]})
    )

    assert rules.thresholds == {"ORPHA:1": 0.2}
    assert rules.weak_signal == {"ORPHA:2"}
    assert decision_rules(model({"weak_signal": "ORPHA:2"})).weak_signal == frozenset()
