from collections.abc import Mapping, Sequence

import numpy as np
from sklearn.metrics import (
    average_precision_score,
    brier_score_loss,
    precision_recall_curve,
    roc_auc_score,
)


def disease_metrics(y: np.ndarray, scores: np.ndarray, calibrated: np.ndarray) -> dict[str, float]:
    return {
        "patients": int(y.sum()),
        "prevalence": round(float(y.mean()), 4),
        "roc_auc": round(float(roc_auc_score(y, scores)), 3),
        "average_precision": round(float(average_precision_score(y, scores)), 3),
        "mean_score": round(float(scores.mean()), 4),
        "mean_calibrated": round(float(calibrated.mean()), 4),
        "brier": round(float(brier_score_loss(y, scores)), 4),
        "brier_calibrated": round(float(brier_score_loss(y, calibrated)), 4),
    }


def disease_auc(y: np.ndarray, scores: np.ndarray) -> np.ndarray:
    return np.array(
        [
            roc_auc_score(y[:, index], scores[:, index])
            if 0 < y[:, index].sum() < len(y)
            else np.nan
            for index in range(y.shape[1])
        ]
    )


def paired_auc_delta(
    y: np.ndarray,
    baseline: np.ndarray,
    candidate: np.ndarray,
    *,
    iterations: int,
    seed: int,
) -> dict[str, float]:
    rng = np.random.default_rng(seed)
    deltas = []
    for _ in range(iterations):
        rows = rng.integers(0, len(y), len(y))
        difference = disease_auc(y[rows], candidate[rows]) - disease_auc(y[rows], baseline[rows])
        deltas.append(np.nanmean(difference))
    observed = np.nanmean(disease_auc(y, candidate) - disease_auc(y, baseline))
    low, high = np.percentile(deltas, [2.5, 97.5])
    return {
        "delta": round(float(observed), 4),
        "ci_low": round(float(low), 4),
        "ci_high": round(float(high), 4),
    }


def ranking(scores: np.ndarray, truth: Sequence[set[int]], rows: np.ndarray) -> dict[str, float]:
    ranks = []
    for row in rows:
        order = np.argsort(-scores[row], kind="stable")
        position = {int(disease): rank for rank, disease in enumerate(order, start=1)}
        ranks.append(min(position[disease] for disease in truth[row]))
    ranks_array = np.array(ranks)
    return {
        "patients": len(ranks),
        **{f"top_{k}": round(float((ranks_array <= k).mean()), 3) for k in (1, 3, 5)},
        "median_rank": float(np.median(ranks_array)),
    }


def best_thresholds(y: np.ndarray, scores: np.ndarray, beta: float = 1.0) -> np.ndarray:
    thresholds = np.full(y.shape[1], 0.5)
    weight = beta**2
    for index in range(y.shape[1]):
        if y[:, index].sum() == 0:
            continue
        precision, recall, cuts = precision_recall_curve(y[:, index], scores[:, index])
        precision, recall = precision[:-1], recall[:-1]
        f_beta = (1 + weight) * precision * recall / np.maximum(weight * precision + recall, 1e-12)
        thresholds[index] = float(cuts[int(np.argmax(f_beta))])
    return thresholds


def alert_thresholds(
    roc_auc: Mapping[str, float],
    thresholds: Mapping[str, float],
    *,
    min_roc_auc: float,
    beta: float,
) -> dict[str, object]:
    alerts = {
        code: round(float(thresholds[code]), 4)
        for code in sorted(roc_auc)
        if roc_auc[code] >= min_roc_auc
    }
    return {
        "alert_beta": beta,
        "alert_min_roc_auc": min_roc_auc,
        "alert_thresholds": alerts,
        "weak_signal": sorted(code for code in roc_auc if code not in alerts),
    }


def threshold_metrics(y: np.ndarray, scores: np.ndarray, threshold: float) -> dict[str, float]:
    predicted = scores >= threshold
    tp = int((predicted & (y == 1)).sum())
    fp = int((predicted & (y == 0)).sum())
    fn = int((~predicted & (y == 1)).sum())
    tn = int((~predicted & (y == 0)).sum())
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {
        "threshold": round(float(threshold), 4),
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "tn": tn,
        "precision": round(precision, 3),
        "recall": round(recall, 3),
        "f1": round(f1, 3),
    }


def top1_confusion(
    scores: np.ndarray, truth: Sequence[set[int]], rows: np.ndarray, size: int
) -> np.ndarray:
    matrix = np.zeros((size, size), dtype=int)
    for row in rows:
        if len(truth[row]) == 1:
            (actual,) = truth[row]
            matrix[actual, int(np.argmax(scores[row]))] += 1
    return matrix


def evaluate(
    y: np.ndarray,
    scores: np.ndarray,
    calibrated: np.ndarray,
    truth: Sequence[set[int]],
    mask: np.ndarray,
    diseases: Sequence[str],
    names: Mapping[str, str],
    thresholds: np.ndarray | None = None,
) -> dict:
    per_disease = {}
    for index, disease in enumerate(diseases):
        if y[mask, index].sum() < 2:
            continue
        per_disease[disease] = {
            "name": names.get(disease, ""),
            **disease_metrics(y[mask, index], scores[mask, index], calibrated[mask, index]),
        }
        if thresholds is not None:
            per_disease[disease] |= threshold_metrics(
                y[mask, index], calibrated[mask, index], thresholds[index]
            )
    case_rows = np.flatnonzero(mask & (y.sum(axis=1) > 0))

    def macro(key: str, digits: int = 3) -> float:
        return round(float(np.mean([m[key] for m in per_disease.values()])), digits)

    result = {
        "rows": int(mask.sum()),
        "macro_roc_auc": macro("roc_auc"),
        "macro_average_precision": macro("average_precision"),
        "macro_brier": macro("brier", 4),
        "macro_brier_calibrated": macro("brier_calibrated", 4),
        "ranking_among_cases": ranking(scores, truth, case_rows),
        "ranking_among_cases_calibrated": ranking(calibrated, truth, case_rows),
    }
    if thresholds is not None:
        result |= {
            "macro_precision": macro("precision"),
            "macro_recall": macro("recall"),
            "macro_f1": macro("f1"),
        }
    return result | {"diseases": per_disease}
