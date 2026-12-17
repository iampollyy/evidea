import argparse
import csv
import json
import time
from pathlib import Path

import numpy as np
from sklearn.metrics import average_precision_score

from evidea_ml.dataset import load_features
from evidea_ml.evaluation import disease_auc, paired_auc_delta, ranking
from evidea_ml.training import build_targets, cross_validate, holdout_split
from evidea_ml.triage import load_triage

VARIANTS = {
    "age_sex": "Age and sex only",
    "age_sex_presence": "Age, sex and whether the admission has ED triage data",
    "labs": "Deployed features: labs, age, sex",
    "labs_vitals": "Labs, age, sex and the six triage vital signs",
}
LEAK_DELTA = 0.05


def summary(
    y: np.ndarray, scores: np.ndarray, truth: list[set[int]], rows: np.ndarray
) -> dict[str, object]:
    auc = disease_auc(y[rows], scores[rows])
    precision = [
        average_precision_score(y[rows, i], scores[rows, i])
        for i in range(y.shape[1])
        if y[rows, i].sum() > 0
    ]
    cases = rows[y[rows].sum(axis=1) > 0]
    return {
        "rows": len(rows),
        "cases": len(cases),
        "macro_roc_auc": round(float(np.nanmean(auc)), 4),
        "macro_average_precision": round(float(np.mean(precision)), 4),
        "top_1": ranking(scores, truth, cases)["top_1"],
        "top_5": ranking(scores, truth, cases)["top_5"],
        "disease_roc_auc": [None if np.isnan(v) else round(float(v), 3) for v in auc],
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--ed", type=Path, required=True)
    parser.add_argument("--features", type=Path, default=Path("data/mimic/features.csv"))
    parser.add_argument(
        "--selected", type=Path, default=Path("data/processed/selected_diseases.csv")
    )
    parser.add_argument("--out", type=Path, default=Path("artifacts/triage_ablation.json"))
    parser.add_argument("--min-patients", type=int, default=15)
    parser.add_argument("--test-size", type=float, default=0.2)
    parser.add_argument("--folds", type=int, default=3)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--bootstrap", type=int, default=1000)
    args = parser.parse_args()
    started = time.monotonic()

    data = load_features(args.features)
    with args.features.open(encoding="utf-8") as handle:
        hadm_ids = [row["hadm_id"] for row in csv.DictReader(handle)]
    vitals, present = load_triage(args.ed, hadm_ids)
    with args.selected.open(encoding="utf-8") as handle:
        names = {row["orpha_code"]: row["name"] for row in csv.DictReader(handle)}

    targets = build_targets(data.labels, args.min_patients)
    train, _ = holdout_split(targets.strata, args.test_size, args.seed)
    y = targets.y[train]
    strata = [targets.strata[row] for row in train]
    truth = [targets.truth[row] for row in train]
    has_triage = present[train]
    all_rows = np.arange(len(train))
    triage_rows = np.flatnonzero(has_triage)

    matrices = {
        "age_sex": data.x[train, :2],
        "age_sex_presence": np.column_stack([data.x[train, :2], has_triage.astype(float)]),
        "labs": data.x[train],
        "labs_vitals": np.column_stack([data.x[train], vitals[train]]),
    }

    scores: dict[str, np.ndarray] = {}
    results = []
    for name, x in matrices.items():
        cv = cross_validate(x, y, strata, folds=args.folds, seed=args.seed, stages=())
        scores[name] = cv.scores
        result = {
            "variant": name,
            "description": VARIANTS[name],
            "features": x.shape[1],
            "fold_macro_roc_auc_std": round(float(np.std(cv.fold_auc)), 4),
            "all_rows": summary(y, cv.scores, truth, all_rows),
            "triage_rows": summary(y, cv.scores, truth, triage_rows),
        }
        results.append(result)
        print(
            name,
            "all",
            result["all_rows"]["macro_roc_auc"],
            "triage",
            result["triage_rows"]["macro_roc_auc"],
            f"{round(time.monotonic() - started)}s",
            flush=True,
        )

    by_name = {result["variant"]: result for result in results}
    leakage = []
    for index, disease in enumerate(targets.diseases):
        before = by_name["age_sex"]["all_rows"]["disease_roc_auc"][index]
        after = by_name["age_sex_presence"]["all_rows"]["disease_roc_auc"][index]
        delta = None if before is None or after is None else round(after - before, 3)
        leakage.append(
            {
                "orpha_code": disease,
                "name": names.get(disease, disease),
                "patients": int(y[:, index].sum()),
                "patients_with_triage": int(y[triage_rows, index].sum()),
                "triage_share_cases": round(float(has_triage[y[:, index] == 1].mean()), 3),
                "age_sex_auc": before,
                "age_sex_presence_auc": after,
                "presence_delta": delta,
                "leak_suspected": delta is not None and delta >= LEAK_DELTA,
                "labs_auc_triage_rows": by_name["labs"]["triage_rows"]["disease_roc_auc"][index],
                "labs_vitals_auc_triage_rows": by_name["labs_vitals"]["triage_rows"][
                    "disease_roc_auc"
                ][index],
            }
        )

    comparison = {
        scope: paired_auc_delta(
            y[rows],
            scores["labs"][rows],
            scores["labs_vitals"][rows],
            iterations=args.bootstrap,
            seed=args.seed,
        )
        for scope, rows in (("all_rows", all_rows), ("triage_rows", triage_rows))
    }

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(
        json.dumps(
            {
                "folds": args.folds,
                "seed": args.seed,
                "bootstrap": args.bootstrap,
                "diseases": targets.diseases,
                "triage_share_controls": round(float(has_triage[y.sum(axis=1) == 0].mean()), 3),
                "results": results,
                "labs_vitals_minus_labs": comparison,
                "per_disease": leakage,
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    print("labs_vitals - labs macro AUC:", comparison)
    print(f"done in {round(time.monotonic() - started)}s")


if __name__ == "__main__":
    main()
