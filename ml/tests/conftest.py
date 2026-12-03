import numpy as np
import pytest

from evidea_ml.training import Targets, build_targets


@pytest.fixture
def synthetic() -> tuple[np.ndarray, Targets]:
    rng = np.random.default_rng(0)
    rows = 600
    x = rng.normal(size=(rows, 6))
    labels: list[set[str]] = [set() for _ in range(rows)]
    for row in range(rows):
        if x[row, 0] > 1.0:
            labels[row].add("ORPHA:1")
        if x[row, 1] > 1.2:
            labels[row].add("ORPHA:2")
        if x[row, 2] > 2.6:
            labels[row].add("ORPHA:3")
    x[rng.random(x.shape) < 0.1] = np.nan
    return x, build_targets(labels, min_patients=15)
