import threading
from typing import Any, cast

from sqlalchemy.orm import Session, sessionmaker

from evidea.modules.predictions.inference import StubModel
from evidea.modules.predictions.worker import PredictionWorker
from evidea.worker import run_forever


class ScriptedWorker(PredictionWorker):
    def __init__(self, outcomes: list[Any], stop: threading.Event) -> None:
        super().__init__(cast(sessionmaker[Session], None), StubModel())
        self.outcomes = outcomes
        self.stop = stop
        self.calls: list[str] = []

    def fail_stuck_runs(self) -> int:
        self.calls.append("stuck")
        return 0

    def process_next(self) -> bool:
        self.calls.append("next")
        outcome = self.outcomes.pop(0)
        if not self.outcomes:
            self.stop.set()
        if isinstance(outcome, Exception):
            raise outcome
        return bool(outcome)


def test_loop_keeps_going_after_errors_and_stops_on_request() -> None:
    stop = threading.Event()
    worker = ScriptedWorker([True, RuntimeError("database hiccup"), False], stop)

    run_forever([worker], poll_interval=0.01, stop=stop)

    assert worker.calls == ["stuck", "next", "stuck", "next", "stuck", "next"]


def test_process_all_counts_processed_runs() -> None:
    stop = threading.Event()
    worker = ScriptedWorker([True, True, False], stop)
    assert worker.process_all() == 2


class CountingJob:
    def __init__(self, busy_steps: int) -> None:
        self.busy_steps = busy_steps
        self.calls = 0

    def step(self) -> bool:
        self.calls += 1
        if self.calls == 3:
            raise RuntimeError("lab hiccup")
        return self.calls <= self.busy_steps


def test_every_job_gets_a_step_and_one_failing_job_does_not_stop_the_others() -> None:
    stop = threading.Event()
    predictions = ScriptedWorker([True, True, True, False], stop)
    lab = CountingJob(busy_steps=5)

    run_forever([predictions, lab], poll_interval=0.01, stop=stop)

    assert predictions.calls.count("next") == 4
    assert lab.calls == 4
