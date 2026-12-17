import argparse
import csv
import json
from collections import Counter, defaultdict
from pathlib import Path

from evidea_ml.mimic import read_table

VITALS = ("temperature", "heartrate", "resprate", "o2sat", "sbp", "dbp")
FIELDS = (*VITALS, "chiefcomplaint")


def share(part: int, total: int) -> float:
    return round(100 * part / total, 1) if total else 0.0


def coverage(rows: list[dict[str, str]], triage: dict[str, dict[str, str]]) -> dict[str, object]:
    with_stay = [row for row in rows if row["stay_id"]]
    with_triage = [triage[row["stay_id"]] for row in with_stay if row["stay_id"] in triage]
    filled = {field: sum(1 for t in with_triage if t[field].strip()) for field in FIELDS}
    all_vitals = sum(1 for t in with_triage if all(t[field].strip() for field in VITALS))
    total = len(rows)
    return {
        "admissions": total,
        "ed_stay_pct": share(len(with_stay), total),
        "triage_pct": share(len(with_triage), total),
        "all_six_vitals_pct": share(all_vitals, total),
        "field_pct": {field: share(count, total) for field, count in filled.items()},
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--ed", type=Path, required=True)
    parser.add_argument("--features", type=Path, default=Path("data/mimic/features.csv"))
    parser.add_argument(
        "--selected", type=Path, default=Path("data/processed/selected_diseases.csv")
    )
    parser.add_argument("--out", type=Path, default=Path("data/mimic/ed_coverage.json"))
    parser.add_argument("--min-patients", type=int, default=15)
    args = parser.parse_args()

    with args.features.open(encoding="utf-8") as handle:
        rows = [
            {key: row[key] for key in ("hadm_id", "labels", "admission_icd10")}
            for row in csv.DictReader(handle)
        ]
    wanted = {row["hadm_id"] for row in rows}

    stays: dict[str, tuple[str, str]] = {}
    stays_per_admission: Counter[str] = Counter()
    for stay in read_table(args.ed, "edstays"):
        hadm = stay["hadm_id"]
        if hadm not in wanted:
            continue
        stays_per_admission[hadm] += 1
        if hadm not in stays or stay["intime"] > stays[hadm][0]:
            stays[hadm] = (stay["intime"], stay["stay_id"])
    for row in rows:
        row["stay_id"] = stays.get(row["hadm_id"], ("", ""))[1]

    stay_ids = {row["stay_id"] for row in rows if row["stay_id"]}
    triage = {t["stay_id"]: t for t in read_table(args.ed, "triage") if t["stay_id"] in stay_ids}

    with args.selected.open(encoding="utf-8") as handle:
        names = {row["orpha_code"]: row["name"] for row in csv.DictReader(handle)}

    by_disease: dict[str, list[dict[str, str]]] = defaultdict(list)
    for row in rows:
        for code in filter(None, row["labels"].split("|")):
            by_disease[code].append(row)

    def split(subset: list[dict[str, str]]) -> dict[str, object]:
        return {
            "all": coverage(subset, triage),
            "cases": coverage([r for r in subset if r["labels"]], triage),
            "controls": coverage([r for r in subset if not r["labels"]], triage),
        }

    icd10_rows = [row for row in rows if row["admission_icd10"] == "1"]
    diseases = sorted(
        (
            {
                "orpha_code": code,
                "name": names.get(code, code),
                "patients": len(members),
                "triage_pct": coverage(members, triage)["triage_pct"],
                "triage_pct_icd10": coverage(
                    [r for r in members if r["admission_icd10"] == "1"], triage
                )["triage_pct"],
            }
            for code, members in by_disease.items()
            if len(members) >= args.min_patients
        ),
        key=lambda item: -item["patients"],
    )

    report = {
        "admissions_with_several_ed_stays": sum(1 for n in stays_per_admission.values() if n > 1),
        "all_rows": split(rows),
        "icd10_rows": split(icd10_rows),
        "diseases": diseases,
    }
    args.out.write_text(json.dumps(report, indent=2), encoding="utf-8")

    for scope in ("all_rows", "icd10_rows"):
        print(scope)
        for group, stats in report[scope].items():
            print(
                f"  {group:<9} n={stats['admissions']:>6}  ed_stay={stats['ed_stay_pct']:>5}%  "
                f"triage={stats['triage_pct']:>5}%  all_vitals={stats['all_six_vitals_pct']:>5}%  "
                f"complaint={stats['field_pct']['chiefcomplaint']:>5}%"
            )
    print(f"admissions with several ED stays: {report['admissions_with_several_ed_stays']}")
    print("per disease (triage %, all rows / ICD-10 rows)")
    for item in diseases:
        print(
            f"  {item['patients']:>5}  {item['triage_pct']:>5}%  {item['triage_pct_icd10']:>5}%  {item['name']}"
        )


if __name__ == "__main__":
    main()
