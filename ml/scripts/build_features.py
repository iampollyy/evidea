import argparse
import csv
import gzip
import json
import random
import time
from collections import defaultdict
from pathlib import Path

from evidea_ml.mimic import read_table

STATS = ("first", "last", "min", "max")
SPECIMEN_INDICES = {"50934", "51678", "50947"}


def select_items(path: Path, coverage: float, numeric: float) -> list[dict[str, str]]:
    with path.open(encoding="utf-8") as handle:
        return [
            row for row in csv.DictReader(handle)
            if row["itemid"] not in SPECIMEN_INDICES
            and float(row["case_coverage"]) >= coverage
            and float(row["control_coverage"]) >= coverage
            and float(row["numeric_share"]) >= numeric
        ]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--hosp", type=Path, required=True)
    parser.add_argument("--out", type=Path, default=Path("data/mimic"))
    parser.add_argument("--coverage", type=float, default=0.5)
    parser.add_argument("--numeric", type=float, default=0.9)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    started = time.monotonic()

    items = select_items(args.out / "lab_items.csv", args.coverage, args.numeric)
    item_ids = {row["itemid"] for row in items}

    labels: dict[str, set[str]] = defaultdict(set)
    sources: dict[str, set[str]] = defaultdict(set)
    case_admissions: dict[str, set[str]] = defaultdict(set)
    with (args.out / "cohort.csv").open(encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            labels[row["subject_id"]].add(row["orpha_code"])
            sources[row["subject_id"]].update(row["sources"].split("|"))
            case_admissions[row["subject_id"]].add(row["hadm_id"])
    with (args.out / "controls.csv").open(encoding="utf-8") as handle:
        controls = {row["subject_id"] for row in csv.DictReader(handle)}

    icd10_admissions: dict[str, set[str]] = defaultdict(set)
    admission_icd10: set[str] = set()
    for row in read_table(args.hosp, "diagnoses_icd"):
        if row["icd_version"] == "10":
            admission_icd10.add(row["hadm_id"])
            if row["subject_id"] in controls:
                icd10_admissions[row["subject_id"]].add(row["hadm_id"])

    candidates = {subject: hadms for subject, hadms in case_admissions.items()}
    candidates |= {subject: icd10_admissions[subject] for subject in controls}

    values: dict[tuple[str, str], dict[str, list]] = defaultdict(dict)
    first_lab: dict[tuple[str, str], str] = {}
    with gzip.open(args.out / "labs.csv.gz", "rt", encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            key = (row["subject_id"], row["hadm_id"])
            if row["hadm_id"] not in candidates.get(row["subject_id"], ()):
                continue
            time_ = row["charttime"]
            if key not in first_lab or time_ < first_lab[key]:
                first_lab[key] = time_
            if row["itemid"] not in item_ids or not row["valuenum"]:
                continue
            value = float(row["valuenum"])
            stat = values[key].get(row["itemid"])
            if stat is None:
                values[key][row["itemid"]] = [time_, value, time_, value, value, value]
                continue
            if time_ < stat[0]:
                stat[0], stat[1] = time_, value
            if time_ >= stat[2]:
                stat[2], stat[3] = time_, value
            stat[4] = min(stat[4], value)
            stat[5] = max(stat[5], value)

    rng = random.Random(args.seed)
    chosen: dict[str, str] = {}
    for subject, hadms in sorted(candidates.items()):
        with_labs = sorted(h for h in hadms if values.get((subject, h)))
        if not with_labs:
            continue
        if subject in labels:
            chosen[subject] = min(with_labs, key=lambda h: first_lab[(subject, h)])
        else:
            chosen[subject] = rng.choice(with_labs)

    patients = {row["subject_id"]: row for row in read_table(args.hosp, "patients")}
    columns = [f"{item['itemid']}_{stat}" for item in items for stat in STATS]
    with (args.out / "features.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["subject_id", "hadm_id", "labels", "sources", "admission_icd10",
                         "gender", "age", *columns])
        for subject, hadm in sorted(chosen.items()):
            person = patients.get(subject, {})
            age = ""
            if person.get("anchor_age") and person.get("anchor_year"):
                year = int(first_lab[(subject, hadm)][:4])
                age = int(person["anchor_age"]) + year - int(person["anchor_year"])
            row = [subject, hadm, "|".join(sorted(labels.get(subject, ()))),
                   "|".join(sorted(sources.get(subject, ()))), int(hadm in admission_icd10),
                   person.get("gender", ""), age]
            for item in items:
                stat = values[(subject, hadm)].get(item["itemid"])
                row.extend([stat[1], stat[3], stat[4], stat[5]] if stat else [""] * len(STATS))
            writer.writerow(row)

    with (args.out / "feature_items.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["itemid", "label", "fluid", "category", "case_coverage", "control_coverage"])
        writer.writerows([item["itemid"], item["label"], item["fluid"], item["category"],
                          item["case_coverage"], item["control_coverage"]] for item in items)

    case_rows = [s for s in chosen if s in labels]
    per_disease: dict[str, int] = defaultdict(int)
    for subject in case_rows:
        for orpha in labels[subject]:
            per_disease[orpha] += 1
    summary = {
        "items": len(items),
        "features": len(columns) + 2,
        "admissions": len(chosen),
        "case_admissions": len(case_rows),
        "case_admissions_icd10": sum(1 for s in case_rows if chosen[s] in admission_icd10),
        "control_admissions": len(chosen) - len(case_rows),
        "multi_label_patients": sum(1 for s in case_rows if len(labels[s]) > 1),
        "cases_without_admission_labs": len(case_admissions) - len(case_rows),
        "patients_per_disease": dict(sorted(per_disease.items(), key=lambda kv: -kv[1])),
        "seconds": round(time.monotonic() - started),
    }
    (args.out / "features_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
