from collections import Counter
from collections.abc import Callable, Sequence
from dataclasses import dataclass

import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import StratifiedKFold, cross_val_predict, train_test_split

HYPERPARAMETERS = {
    "learning_rate": 0.05,
    "max_iter": 300,
    "max_leaf_nodes": 15,
    "min_samples_leaf": 20,
    "l2_regularization": 1.0,
    "class_weight": "balanced",
    "early_stopping": False,
}
STAGES = (10, 25, 50, 100, 150, 200, 250, 300)
MIN_STRATUM = 10


@dataclass
class Targets:
    diseases: list[str]
    y: np.ndarray
    truth: list[set[int]]
    strata: list[str]


@dataclass
class CrossValidation:
    scores: np.ndarray
    fold_auc: list[float]
    stages: list[int]
    train_stage_auc: np.ndarray
    validation_stage_auc: np.ndarray


def make_model(seed: int, **overrides: object) -> HistGradientBoostingClassifier:
    return HistGradientBoostingClassifier(**{**HYPERPARAMETERS, **overrides}, random_state=seed)


def make_calibrator() -> LogisticRegression:
    return LogisticRegression(C=1e6)


def build_targets(labels: Sequence[set[str]], min_patients: int) -> Targets:
    counts = Counter(disease for row in labels for disease in row)
    diseases = sorted(d for d, n in counts.items() if n >= min_patients)
    column = {disease: index for index, disease in enumerate(diseases)}
    y = np.zeros((len(labels), len(diseases)), dtype=int)
    for row, row_labels in enumerate(labels):
        for disease in row_labels & column.keys():
            y[row, column[disease]] = 1
    truth = [{column[d] for d in row & column.keys()} for row in labels]
    rarest = [
        min(row & column.keys(), key=lambda d: (counts[d], d), default="control") for row in labels
    ]
    sizes = Counter(rarest)
    strata = [s if sizes[s] >= MIN_STRATUM else "control" for s in rarest]
    return Targets(diseases, y, truth, strata)


def holdout_split(
    strata: Sequence[str], test_size: float, seed: int
) -> tuple[np.ndarray, np.ndarray]:
    rows = np.arange(len(strata))
    train, test = train_test_split(rows, test_size=test_size, stratify=strata, random_state=seed)
    return np.sort(train), np.sort(test)


def macro_auc(y: np.ndarray, scores: np.ndarray) -> float:
    values = [
        roc_auc_score(y[:, index], scores[:, index])
        for index in range(y.shape[1])
        if 0 < y[:, index].sum() < len(y)
    ]
    return float(np.mean(values)) if values else float("nan")


def staged_auc(
    model: HistGradientBoostingClassifier, x: np.ndarray, y: np.ndarray, stages: Sequence[int]
) -> list[float]:
    wanted = set(stages)
    if not wanted:
        return []
    if y.min() == y.max():
        return [float("nan")] * len(stages)
    return [
        float(roc_auc_score(y, raw))
        for stage, raw in enumerate(model.staged_decision_function(x), start=1)
        if stage in wanted
    ]


def cross_validate(
    x: np.ndarray,
    y: np.ndarray,
    strata: Sequence[str],
    *,
    folds: int,
    seed: int,
    stages: Sequence[int] = STAGES,
    on_fold: Callable[[int], None] | None = None,
    **overrides: object,
) -> CrossValidation:
    splitter = StratifiedKFold(n_splits=folds, shuffle=True, random_state=seed)
    scores = np.zeros(y.shape)
    stage_count = len(stages)
    train_curve = np.full((folds, y.shape[1], stage_count), np.nan)
    validation_curve = np.full((folds, y.shape[1], stage_count), np.nan)
    fold_auc = []
    for fold, (train, test) in enumerate(splitter.split(x, strata)):
        for index in range(y.shape[1]):
            model = make_model(seed, **overrides).fit(x[train], y[train, index])
            train_curve[fold, index] = staged_auc(model, x[train], y[train, index], stages)
            validation_curve[fold, index] = staged_auc(model, x[test], y[test, index], stages)
            scores[test, index] = model.predict_proba(x[test])[:, 1]
        fold_auc.append(macro_auc(y[test], scores[test]))
        if on_fold:
            on_fold(fold + 1)
    return CrossValidation(
        scores=scores,
        fold_auc=fold_auc,
        stages=list(stages),
        train_stage_auc=np.nanmean(train_curve, axis=1),
        validation_stage_auc=np.nanmean(validation_curve, axis=1),
    )


def logit(scores: np.ndarray) -> np.ndarray:
    clipped = np.clip(scores, 1e-6, 1 - 1e-6)
    return np.log(clipped / (1 - clipped))


def fit_calibration(
    scores: np.ndarray, y: np.ndarray, *, folds: int, seed: int
) -> tuple[np.ndarray, list[tuple[float, float]]]:
    logits = logit(scores)
    splitter = StratifiedKFold(n_splits=folds, shuffle=True, random_state=seed)
    calibrated = np.column_stack(
        [
            cross_val_predict(
                make_calibrator(),
                logits[:, [index]],
                y[:, index],
                cv=splitter,
                method="predict_proba",
            )[:, 1]
            for index in range(y.shape[1])
        ]
    )
    parameters = []
    for index in range(y.shape[1]):
        fitted = make_calibrator().fit(logits[:, [index]], y[:, index])
        parameters.append((float(fitted.coef_[0, 0]), float(fitted.intercept_[0])))
    return calibrated, parameters


def apply_calibration(scores: np.ndarray, parameters: Sequence[tuple[float, float]]) -> np.ndarray:
    slopes = np.array([slope for slope, _ in parameters])
    intercepts = np.array([intercept for _, intercept in parameters])
    return 1.0 / (1.0 + np.exp(-(slopes * logit(scores) + intercepts)))


def fit_models(x: np.ndarray, y: np.ndarray, *, seed: int) -> list[HistGradientBoostingClassifier]:
    return [make_model(seed).fit(x, y[:, index]) for index in range(y.shape[1])]


def predict(models: Sequence[HistGradientBoostingClassifier], x: np.ndarray) -> np.ndarray:
    return np.column_stack([model.predict_proba(x)[:, 1] for model in models])


def learning_curve(
    x: np.ndarray,
    y: np.ndarray,
    strata: Sequence[str],
    *,
    fractions: Sequence[float],
    validation_size: float,
    seed: int,
    on_step: Callable[[float], None] | None = None,
) -> list[dict[str, float]]:
    fit_rows, validation_rows = holdout_split(strata, validation_size, seed)
    fit_strata = [strata[row] for row in fit_rows]
    points = []
    for fraction in fractions:
        if fraction < 1:
            subset, _ = train_test_split(
                fit_rows, train_size=fraction, stratify=fit_strata, random_state=seed
            )
        else:
            subset = fit_rows
        models = fit_models(x[subset], y[subset], seed=seed)
        points.append(
            {
                "fraction": float(fraction),
                "rows": len(subset),
                "train_auc": round(macro_auc(y[subset], predict(models, x[subset])), 4),
                "validation_auc": round(
                    macro_auc(y[validation_rows], predict(models, x[validation_rows])), 4
                ),
            }
        )
        if on_step:
            on_step(fraction)
    return points
