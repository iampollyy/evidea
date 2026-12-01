import argparse
import csv
import json
import sys
import time
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

import joblib
import numpy as np
import sklearn
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, brier_score_loss, roc_auc_score
from sklearn.model_selection import StratifiedKFold, cross_val_predict

from evidea_ml.dataset import load_features


def make_model(seed: int) -> HistGradientBoostingClassifier:
    return HistGradientBoostingClassifier(
        learning_rate=0.05,
        max_iter=300,
        max_leaf_nodes=15,
        min_samples_leaf=20,
        l2_regularization=1.0,
        class_weight="balanced",
        random_state=seed,
    )


def make_calibrator() -> LogisticRegression:
    return LogisticRegression(C=1e6)


def logit(scores: np.ndarray) -> np.ndarray:
    clipped = np.clip(scores, 1e-6, 1 - 1e-6)
    return np.log(clipped / (1 - clipped))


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


def ranking(scores: np.ndarray, truth: list[set[int]], rows: np.ndarray) -> dict[str, float]:
    ranks = []
    for row in rows:
        order = np.argsort(-scores[row])
        position = {disease: rank for rank, disease in enumerate(order, start=1)}
        ranks.append(min(position[disease] for disease in truth[row]))
    ranks_array = np.array(ranks)
    return {
        "patients": len(ranks),
        **{f"top_{k}": round(float((ranks_array <= k).mean()), 3) for k in (1, 3, 5)},
        "median_rank": float(np.median(ranks_array)),
    }


def evaluate(y: np.ndarray, scores: np.ndarray, calibrated: np.ndarray, truth: list[set[int]],
             mask: np.ndarray, diseases: list[str], names: dict[str, str]) -> dict:
    per_disease = {}
    for index, disease in enumerate(diseases):
        if y[mask, index].sum() >= 2:
            per_disease[disease] = {"name": names.get(disease, ""),
                                    **disease_metrics(y[mask, index], scores[mask, index],
                                                    calibrated[mask, index])}
    case_rows = np.flatnonzero(mask & (y.sum(axis=1) > 0))

    def macro(key: str, digits: int = 3) -> float:
        return round(float(np.mean([m[key] for m in per_disease.values()])), digits)

    return {
        "macro_roc_auc": macro("roc_auc"),
        "macro_average_precision": macro("average_precision"),
        "macro_brier": macro("brier", 4),
        "macro_brier_calibrated": macro("brier_calibrated", 4),
        "ranking_among_cases": ranking(scores, truth, case_rows),
        "ranking_among_cases_calibrated": ranking(calibrated, truth, case_rows),
        "diseases": per_disease,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--features", type=Path, default=Path("data/mimic/features.csv"))
    parser.add_argument("--selected", type=Path, default=Path("data/processed/selected_diseases.csv"))
    parser.add_argument("--out", type=Path, default=Path("artifacts"))
    parser.add_argument("--min-patients", type=int, default=15)
    parser.add_argument("--folds", type=int, default=5)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    started = time.monotonic()
    sys.stdout.reconfigure(encoding="utf-8")

    data = load_features(args.features)
    with args.selected.open(encoding="utf-8") as handle:
        names = {row["orpha_code"]: row["name"] for row in csv.DictReader(handle)}
    counts = Counter(disease for labels in data.labels for disease in labels)
    diseases = sorted(d for d, n in counts.items() if n >= args.min_patients)
    column = {disease: index for index, disease in enumerate(diseases)}
    y = np.zeros((len(data.subjects), len(diseases)), dtype=int)
    for row, labels in enumerate(data.labels):
        for disease in labels & column.keys():
            y[row, column[disease]] = 1
    truth = [{column[d] for d in labels & column.keys()} for labels in data.labels]

    strata = [min(labels & column.keys(), key=lambda d: counts[d], default="control")
              for labels in data.labels]
    folds = StratifiedKFold(n_splits=args.folds, shuffle=True, random_state=args.seed)
    scores = np.zeros(y.shape)
    for fold, (train, test) in enumerate(folds.split(data.x, strata), start=1):
        for index in range(len(diseases)):
            model = make_model(args.seed).fit(data.x[train], y[train, index])
            scores[test, index] = model.predict_proba(data.x[test])[:, 1]
        print(f"fold {fold}/{args.folds} done, {round(time.monotonic() - started)}s", flush=True)

    logits = logit(scores)
    calibration_folds = StratifiedKFold(n_splits=args.folds, shuffle=True, random_state=args.seed)
    calibrated = np.column_stack([
        cross_val_predict(make_calibrator(), logits[:, [index]], y[:, index],
                          cv=calibration_folds, method="predict_proba")[:, 1]
        for index in range(len(diseases))
    ])
    calibrators = {}
    for index, disease in enumerate(diseases):
        fitted = make_calibrator().fit(logits[:, [index]], y[:, index])
        calibrators[disease] = (float(fitted.coef_[0, 0]), float(fitted.intercept_[0]))

    everyone = np.ones(len(data.subjects), dtype=bool)
    metrics = {
        "all": evaluate(y, scores, calibrated, truth, everyone, diseases, names),
        "icd10_admissions": evaluate(y, scores, calibrated, truth, data.icd10, diseases, names),
    }

    models = {disease: make_model(args.seed).fit(data.x, y[:, index])
              for index, disease in enumerate(diseases)}
    args.out.mkdir(parents=True, exist_ok=True)
    trained_at = datetime.now(UTC).isoformat(timespec="seconds")
    joblib.dump(
        {"features": data.features, "diseases": diseases, "names": {d: names.get(d, "") for d in diseases},
         "models": models, "calibration": calibrators, "trained_at": trained_at,
         "sklearn": sklearn.__version__},
        args.out / "model.joblib",
    )
    np.savez_compressed(args.out / "oof_scores.npz", diseases=np.array(diseases), y=y,
                        scores=scores, calibrated=calibrated, icd10=data.icd10)
    report = {
        "trained_at": trained_at,
        "rows": len(data.subjects),
        "cases": int((y.sum(axis=1) > 0).sum()),
        "features": len(data.features),
        "diseases": len(diseases),
        "folds": args.folds,
        "seed": args.seed,
        "metrics": metrics,
        "seconds": round(time.monotonic() - started),
    }
    (args.out / "metrics.json").write_text(json.dumps(report, indent=2), encoding="utf-8")

    with (args.out / "metrics_by_disease.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        columns = ["patients", "prevalence", "roc_auc", "average_precision", "mean_score",
                   "mean_calibrated", "brier", "brier_calibrated"]
        writer.writerow(["orpha_code", "name", "subset", *columns])
        for subset, result in metrics.items():
            for disease, m in result["diseases"].items():
                writer.writerow([disease, m["name"], subset, *(m[c] for c in columns)])

    for subset, result in metrics.items():
        print(f"\n{subset}: macro ROC AUC {result['macro_roc_auc']}, "
              f"macro AP {result['macro_average_precision']}, "
              f"Brier {result['macro_brier']} -> {result['macro_brier_calibrated']}, "
              f"ranking {result['ranking_among_cases']}, "
              f"calibrated ranking {result['ranking_among_cases_calibrated']}")
    print(f"\n{'patients':>8} {'auc_all':>7} {'auc_icd10':>9} {'ap_all':>6} {'ap_icd10':>8}")
    for disease in diseases:
        a = metrics["all"]["diseases"].get(disease, {})
        b = metrics["icd10_admissions"]["diseases"].get(disease, {})
        print(f"{a.get('patients', 0):8d} {a.get('roc_auc', 0):7.3f} {b.get('roc_auc', 0):9.3f} "
              f"{a.get('average_precision', 0):6.3f} {b.get('average_precision', 0):8.3f}  {names.get(disease, disease)}")


if __name__ == "__main__":
    main()
