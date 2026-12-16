import argparse
import csv
import json
import sys
from datetime import datetime
from pathlib import Path

import joblib
import numpy as np

from evidea_ml.evaluation import alert_thresholds, best_thresholds
from evidea_ml.lab_mapping import load_mapping

NAME = "evidea-gbm"
UNINFORMATIVE_INHERITANCE = {"Not applicable", "Unknown"}
MIN_ALERT_ROC_AUC = 0.75
ALERT_BETA = 2.0


def sql_text(value: str) -> str:
    return "NULL" if not value else "'" + value.replace("'", "''") + "'"


def disease_rows(path: Path, codes: set[str]) -> list[str]:
    with path.open(encoding="utf-8") as handle:
        selected = {row["orpha_code"]: row for row in csv.DictReader(handle)}
    missing = codes - selected.keys()
    if missing:
        sys.exit(f"diseases missing from {path}: {', '.join(sorted(missing))}")
    rows = []
    for code in sorted(codes):
        row = selected[code]
        icd = row["icd10_exact"].split("|")[0].rstrip("+")
        inheritance = ", ".join(
            value for value in row["inheritance"].split("|")
            if value and value not in UNINFORMATIVE_INHERITANCE
        )
        rows.append(f"    ({sql_text(code)}, {sql_text(row['name'])}, {sql_text(icd)}, "
                    f"{sql_text(inheritance)}, TRUE)")
    return rows


def validation_thresholds(path: Path, beta: float) -> dict[str, float]:
    scores = np.load(path)
    train = scores["train"]
    thresholds = best_thresholds(scores["y"][train], scores["calibrated"][train], beta)
    return dict(zip(map(str, scores["diseases"]), map(float, thresholds), strict=True))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", type=Path, default=Path("artifacts/model.joblib"))
    parser.add_argument("--metrics", type=Path, default=Path("artifacts/metrics.json"))
    parser.add_argument("--scores", type=Path, default=Path("artifacts/scores.npz"))
    parser.add_argument("--selected", type=Path, default=Path("data/processed/selected_diseases.csv"))
    parser.add_argument("--out", type=Path, default=Path("artifacts/evidea_model.joblib"))
    parser.add_argument("--min-alert-roc-auc", type=float, default=MIN_ALERT_ROC_AUC)
    parser.add_argument("--alert-beta", type=float, default=ALERT_BETA)
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")

    trained = joblib.load(args.model)
    mapping = {m.itemid: m for m in load_mapping()}
    features, units, missing = [], {}, []
    for name in trained["features"]:
        itemid, _, stat = name.rpartition("_")
        if not itemid.isdigit():
            features.append(name)
            continue
        if itemid not in mapping:
            missing.append(name)
            continue
        features.append(f"{mapping[itemid].code}_{stat}")
        units[mapping[itemid].code] = mapping[itemid].unit
    if missing:
        sys.exit(f"features without a lab mapping: {', '.join(missing)}")

    trained_at = datetime.fromisoformat(trained["trained_at"])
    version = f"1.0.0+{trained_at:%Y%m%d%H%M}"
    joblib.dump(
        {
            "name": NAME,
            "version": version,
            "trained_at": trained["trained_at"],
            "sklearn": trained["sklearn"],
            "features": features,
            "units": units,
            "names": trained["names"],
            "models": trained["models"],
            "calibration": trained["calibration"],
        },
        args.out,
    )

    report = json.loads(args.metrics.read_text(encoding="utf-8"))
    subset = report["metrics"]["test"]["icd10_admissions"]
    metrics = {
        "split": "test",
        "subset": "icd10_admissions",
        "diseases": report["diseases"],
        "rows": report["rows"],
        "train_rows": report["train_rows"],
        "test_rows": report["test_rows"],
        "macro_roc_auc": subset["macro_roc_auc"],
        "macro_average_precision": subset["macro_average_precision"],
        "macro_f1": subset["macro_f1"],
        **{
            k: v
            for k, v in subset["ranking_among_cases_calibrated"].items()
            if k.startswith("top_")
        },
        **alert_thresholds(
            {
                code: disease["roc_auc"]
                for code, disease in report["metrics"]["validation"]["all"]["diseases"].items()
            },
            validation_thresholds(args.scores, args.alert_beta),
            min_roc_auc=args.min_alert_roc_auc,
            beta=args.alert_beta,
        ),
    }
    activate = args.out.with_name("register_model.sql")
    activate.write_text(
        "BEGIN;\n"
        f"UPDATE model_versions SET is_active = FALSE WHERE is_active AND version <> {sql_text(version)};\n"
        "INSERT INTO model_versions (name, version, artifact_uri, eval_metrics, trained_at, is_active)\n"
        f"VALUES ({sql_text(NAME)}, {sql_text(version)}, {sql_text(args.out.name)},\n"
        f"        {sql_text(json.dumps(metrics))}, {sql_text(trained['trained_at'])}, TRUE)\n"
        "ON CONFLICT (version) DO UPDATE SET\n"
        "    is_active = TRUE,\n"
        "    eval_metrics = EXCLUDED.eval_metrics;\n"
        "\n"
        "INSERT INTO diseases (orpha_code, name, icd_code, inheritance_type, is_active) VALUES\n"
        + ",\n".join(disease_rows(args.selected, set(trained["models"])))
        + "\nON CONFLICT (orpha_code) DO UPDATE SET\n"
        "    is_active = TRUE,\n"
        "    icd_code = COALESCE(diseases.icd_code, EXCLUDED.icd_code),\n"
        "    inheritance_type = COALESCE(diseases.inheritance_type, EXCLUDED.inheritance_type),\n"
        "    updated_at = now();\n"
        "COMMIT;\n",
        encoding="utf-8",
    )
    print(f"{NAME} {version}: {len(features)} features, {len(units)} lab codes, "
          f"{len(trained['models'])} diseases -> {args.out}, {activate}")


if __name__ == "__main__":
    main()
