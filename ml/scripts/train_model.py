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
from sklearn.metrics import average_precision_score, roc_auc_score
from sklearn.model_selection import StratifiedKFold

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


def disease_metrics(y: np.ndarray, scores: np.ndarray) -> dict[str, float]:
    return {
        "patients": int(y.sum()),
        "prevalence": round(float(y.mean()), 4),
        "roc_auc": round(float(roc_auc_score(y, scores)), 3),
        "average_precision": round(float(average_precision_score(y, scores)), 3),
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


def evaluate(y: np.ndarray, scores: np.ndarray, truth: list[set[int]], mask: np.ndarray,
             diseases: list[str], names: dict[str, str]) -> dict:
    per_disease = {}
    for index, disease in enumerate(diseases):
        if y[mask, index].sum() >= 2:
            per_disease[disease] = {"name": names.get(disease, ""),
                                    **disease_metrics(y[mask, index], scores[mask, index])}
    case_rows = np.flatnonzero(mask & (y.sum(axis=1) > 0))
    return {
        "macro_roc_auc": round(float(np.mean([m["roc_auc"] for m in per_disease.values()])), 3),
        "macro_average_precision": round(
            float(np.mean([m["average_precision"] for m in per_disease.values()])), 3),
        "ranking_among_cases": ranking(scores, truth, case_rows),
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

    everyone = np.ones(len(data.subjects), dtype=bool)
    metrics = {
        "all": evaluate(y, scores, truth, everyone, diseases, names),
        "icd10_admissions": evaluate(y, scores, truth, data.icd10, diseases, names),
    }

    models = {disease: make_model(args.seed).fit(data.x, y[:, index])
              for index, disease in enumerate(diseases)}
    args.out.mkdir(parents=True, exist_ok=True)
    trained_at = datetime.now(UTC).isoformat(timespec="seconds")
    joblib.dump(
        {"features": data.features, "diseases": diseases, "names": {d: names.get(d, "") for d in diseases},
         "models": models, "trained_at": trained_at, "sklearn": sklearn.__version__},
        args.out / "model.joblib",
    )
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
        writer.writerow(["orpha_code", "name", "subset", "patients", "prevalence", "roc_auc",
                         "average_precision"])
        for subset, result in metrics.items():
            for disease, m in result["diseases"].items():
                writer.writerow([disease, m["name"], subset, m["patients"], m["prevalence"],
                                 m["roc_auc"], m["average_precision"]])

    for subset, result in metrics.items():
        print(f"\n{subset}: macro ROC AUC {result['macro_roc_auc']}, "
              f"macro AP {result['macro_average_precision']}, ranking {result['ranking_among_cases']}")
    print(f"\n{'patients':>8} {'auc_all':>7} {'auc_icd10':>9} {'ap_all':>6} {'ap_icd10':>8}")
    for disease in diseases:
        a = metrics["all"]["diseases"].get(disease, {})
        b = metrics["icd10_admissions"]["diseases"].get(disease, {})
        print(f"{a.get('patients', 0):8d} {a.get('roc_auc', 0):7.3f} {b.get('roc_auc', 0):9.3f} "
              f"{a.get('average_precision', 0):6.3f} {b.get('average_precision', 0):8.3f}  {names.get(disease, disease)}")


if __name__ == "__main__":
    main()
