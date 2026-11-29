import argparse
import csv
import json
import math
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path

from evidea_ml.hpo import LAB_ROOTS, Ontology, load_ontology
from evidea_ml.orphadata import (
    Disorder,
    read_icd10,
    read_natural_history,
    read_phenotypes,
    release_of,
)

ALLOWED_TYPES = {"Disease", "Clinical syndrome", "Biological anomaly"}
EARLY_ONLY_ONSETS = {"Antenatal", "Neonatal"}
EXCLUDED_ICD_CHAPTERS = ("A", "B", "O")


@dataclass
class Candidate:
    disorder: Disorder
    vector: dict[str, float]
    lab_terms: list[str]
    lab_weight: float
    icd_exact: list[str]


def build_vector(disorder: Disorder, ontology: Ontology) -> dict[str, float]:
    vector: dict[str, float] = {}
    for phenotype in disorder.phenotypes:
        hpo_id = ontology.resolve(phenotype.hpo_id)
        if hpo_id and phenotype.frequency > 0:
            vector[hpo_id] = max(vector.get(hpo_id, 0.0), phenotype.frequency)
    return vector


def cosine(left: dict[str, float], right: dict[str, float]) -> float:
    if len(left) > len(right):
        left, right = right, left
    dot = sum(value * right.get(key, 0.0) for key, value in left.items())
    norm = math.sqrt(sum(v * v for v in left.values()) * sum(v * v for v in right.values()))
    return dot / norm if norm else 0.0


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--raw", type=Path, default=Path("data/raw"))
    parser.add_argument("--out", type=Path, default=Path("data/processed"))
    parser.add_argument("--top", type=int, default=150)
    parser.add_argument("--min-phenotypes", type=int, default=10)
    parser.add_argument("--min-lab", type=int, default=2)
    parser.add_argument("--min-lab-weight", type=float, default=1.5)
    parser.add_argument("--max-similarity", type=float, default=0.8)
    args = parser.parse_args()

    ontology = load_ontology(args.raw / "hp.obo")
    disorders = read_phenotypes(args.raw / "en_product4.xml")
    icd10 = read_icd10(args.raw / "en_product1.xml")
    history = read_natural_history(args.raw / "en_product9_ages.xml")

    icd_owners: dict[str, set[str]] = defaultdict(set)
    for code, mapping in icd10.items():
        for icd in mapping:
            icd_owners[icd].add(code)

    funnel: Counter[str] = Counter(annotated=len(disorders))
    candidates: list[Candidate] = []
    for code, disorder in disorders.items():
        if disorder.disorder_type not in ALLOWED_TYPES:
            continue
        funnel["allowed_type"] += 1
        vector = build_vector(disorder, ontology)
        if len(vector) < args.min_phenotypes:
            continue
        funnel["enough_phenotypes"] += 1
        lab_terms = [hpo_id for hpo_id in vector if ontology.is_lab(hpo_id)]
        lab_weight = sum(vector[hpo_id] for hpo_id in lab_terms)
        if len(lab_terms) < args.min_lab or lab_weight < args.min_lab_weight:
            continue
        funnel["enough_lab_phenotypes"] += 1
        disorder.icd10 = icd10.get(code, {})
        if not disorder.icd10:
            continue
        funnel["has_icd10"] += 1
        if all(icd.startswith(EXCLUDED_ICD_CHAPTERS) for icd in disorder.icd10):
            continue
        funnel["not_infection_or_pregnancy"] += 1
        disorder.onsets, disorder.inheritance = history.get(code, ([], []))
        if disorder.onsets and set(disorder.onsets) <= EARLY_ONLY_ONSETS:
            continue
        funnel["not_neonatal_only"] += 1
        icd_exact = sorted(
            icd
            for icd, relation in disorder.icd10.items()
            if relation == "E" and icd_owners[icd] == {code}
        )
        candidates.append(
            Candidate(
                disorder=disorder,
                vector=vector,
                lab_terms=lab_terms,
                lab_weight=lab_weight,
                icd_exact=icd_exact,
            )
        )

    candidates.sort(
        key=lambda c: (
            -bool(c.icd_exact),
            -c.lab_weight,
            -len(c.vector),
            int(c.disorder.orpha_code),
        )
    )

    selected: list[Candidate] = []
    dropped_similar: list[dict[str, object]] = []
    for candidate in candidates:
        twin = max(selected, key=lambda s: cosine(s.vector, candidate.vector), default=None)
        similarity = cosine(twin.vector, candidate.vector) if twin else 0.0
        if twin and similarity >= args.max_similarity:
            dropped_similar.append(
                {
                    "orpha_code": candidate.disorder.orpha_code,
                    "name": candidate.disorder.name,
                    "similar_to": twin.disorder.orpha_code,
                    "similarity": round(similarity, 3),
                }
            )
            continue
        selected.append(candidate)
        if len(selected) == args.top:
            break
    funnel["selected"] = len(selected)

    args.out.mkdir(parents=True, exist_ok=True)
    with (args.out / "selected_diseases.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(
            [
                "orpha_code",
                "name",
                "disorder_type",
                "n_phenotypes",
                "n_lab_phenotypes",
                "lab_weight",
                "icd10_exact",
                "icd10_all",
                "onsets",
                "inheritance",
            ]
        )
        for c in selected:
            d = c.disorder
            writer.writerow(
                [
                    f"ORPHA:{d.orpha_code}",
                    d.name,
                    d.disorder_type,
                    len(c.vector),
                    len(c.lab_terms),
                    round(c.lab_weight, 3),
                    "|".join(c.icd_exact),
                    "|".join(f"{icd}:{rel}" for icd, rel in sorted(d.icd10.items())),
                    "|".join(d.onsets),
                    "|".join(d.inheritance),
                ]
            )

    with (args.out / "disease_phenotypes.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(
            ["orpha_code", "hpo_id", "hpo_term", "frequency_label", "frequency", "is_lab"]
        )
        for c in selected:
            for phenotype in c.disorder.phenotypes:
                hpo_id = ontology.resolve(phenotype.hpo_id)
                if not hpo_id:
                    continue
                writer.writerow(
                    [
                        f"ORPHA:{c.disorder.orpha_code}",
                        hpo_id,
                        ontology.terms[hpo_id].name,
                        phenotype.frequency_label,
                        phenotype.frequency,
                        int(ontology.is_lab(hpo_id)),
                    ]
                )

    codes = ",\n    ".join(f"'ORPHA:{c.disorder.orpha_code}'" for c in selected)
    (args.out / "activate_selected_diseases.sql").write_text(
        "BEGIN;\n"
        "UPDATE diseases SET is_active = orpha_code IN (\n"
        f"    {codes}\n"
        ");\n"
        "COMMIT;\n",
        encoding="utf-8",
    )

    report = {
        "sources": {
            "orphadata_product4": release_of(args.raw / "en_product4.xml").__dict__,
            "orphadata_product1": release_of(args.raw / "en_product1.xml").__dict__,
            "orphadata_product9": release_of(args.raw / "en_product9_ages.xml").__dict__,
            "hpo": ontology.version,
        },
        "parameters": {
            "top": args.top,
            "min_phenotypes": args.min_phenotypes,
            "min_lab": args.min_lab,
            "min_lab_weight": args.min_lab_weight,
            "excluded_icd10_chapters": list(EXCLUDED_ICD_CHAPTERS),
            "max_similarity": args.max_similarity,
            "allowed_types": sorted(ALLOWED_TYPES),
            "lab_roots": list(LAB_ROOTS),
        },
        "funnel": dict(funnel),
        "candidates_with_exact_icd10": sum(bool(c.icd_exact) for c in candidates),
        "selected_with_exact_icd10": sum(bool(c.icd_exact) for c in selected),
        "dropped_as_similar": dropped_similar,
    }
    (args.out / "selection_report.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(json.dumps({k: report[k] for k in report if k != "dropped_as_similar"}, indent=2))


if __name__ == "__main__":
    main()
