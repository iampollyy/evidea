import logging
from collections.abc import Iterator, Mapping, Sequence
from pathlib import Path
from typing import Any, cast
from uuid import uuid4

import pytest
import structlog
from sqlalchemy.orm import Session, sessionmaker
from structlog.testing import capture_logs

from evidea.modules.predictions.inference import (
    Candidate,
    InferenceModel,
    ScoredDisease,
    StubModel,
)
from evidea.modules.predictions.worker import ClaimedRun, PredictionWorker
from evidea.worker import load_model

CANDIDATES = [
    Candidate(disease_id=uuid4(), orpha_code="ORPHA:1", name="Alpha"),
    Candidate(disease_id=uuid4(), orpha_code="ORPHA:2", name="Beta"),
]
SNAPSHOT = {
    "lab_input": [
        {"code": "HGB", "value": 9.1, "unit": "g/dL", "collected_at": "2026-11-01T08:00:00Z"},
        {"code": "PLT", "value": 812, "unit": "K/uL", "collected_at": "2026-11-01T08:00:00Z"},
    ],
    "demographics": {"age_years": 52, "sex": "female"},
}


@pytest.fixture(autouse=True)
def log_every_level() -> Iterator[None]:
    previous = structlog.get_config()
    structlog.configure(wrapper_class=structlog.make_filtering_bound_logger(logging.DEBUG))
    yield
    structlog.configure(**previous)


class BrokenModel(StubModel):
    def predict(
        self, snapshot: Mapping[str, Any], candidates: Sequence[Candidate]
    ) -> list[ScoredDisease]:
        raise ValueError("bad input")


class OneRunWorker(PredictionWorker):
    def __init__(self, model: InferenceModel) -> None:
        super().__init__(cast(sessionmaker[Session], None), model)
        self.run = ClaimedRun(uuid4(), uuid4(), SNAPSHOT, CANDIDATES)
        self.finished: list[str] = []

    def _claim(self) -> ClaimedRun:
        return self.run

    def _finish(
        self,
        claimed: ClaimedRun,
        *,
        status: str,
        results: list[ScoredDisease] | None = None,
        error: str | None = None,
    ) -> None:
        self.finished.append(status)


def test_scored_run_logs_model_input_size_latency_and_hypotheses() -> None:
    worker = OneRunWorker(StubModel(top_k=2))

    with capture_logs() as logs:
        worker.process_next()

    (event,) = [entry for entry in logs if entry["event"] == "prediction_scored"]
    assert event["run_id"] == str(worker.run.id)
    assert (event["model"], event["model_version"]) == ("evidea-stub", "stub")
    assert event["lab_values"] == 2
    assert event["candidates"] == 2
    assert event["latency_ms"] >= 0
    assert {h["orpha_code"] for h in event["hypotheses"]} == {"ORPHA:1", "ORPHA:2"}
    assert all(0 <= h["score"] <= 1 for h in event["hypotheses"])
    assert "HGB" not in str(event)
    assert worker.finished == ["completed"]


def test_failed_prediction_is_logged_with_the_model_and_marked_failed() -> None:
    worker = OneRunWorker(BrokenModel())

    with capture_logs() as logs:
        worker.process_next()

    (event,) = [entry for entry in logs if entry["event"] == "prediction_failed"]
    assert event["log_level"] == "error"
    assert event["model"] == "evidea-stub"
    assert worker.finished == ["failed"]


def test_without_a_model_path_the_worker_uses_the_stub() -> None:
    with capture_logs() as logs:
        model = load_model(None)

    assert isinstance(model, StubModel)
    assert logs[0]["event"] == "model_loaded"


def test_missing_model_file_stops_the_worker_with_a_logged_error(tmp_path: Path) -> None:
    missing = tmp_path / "absent.joblib"

    with capture_logs() as logs, pytest.raises(SystemExit) as stopped:
        load_model(missing)

    assert stopped.value.code == 1
    assert logs[0]["event"] == "model_load_failed"
    assert logs[0]["path"] == str(missing)
    assert logs[0]["log_level"] == "error"


def test_corrupt_model_file_stops_the_worker(tmp_path: Path) -> None:
    corrupt = tmp_path / "model.joblib"
    corrupt.write_bytes(b"not a model")

    with capture_logs() as logs, pytest.raises(SystemExit):
        load_model(corrupt)

    assert logs[0]["event"] == "model_load_failed"
