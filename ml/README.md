# EVIDEA ML

Data preparation, training and explanations for the EVIDEA rare disease models.

## Setup

```bash
cd ml
python -m venv .venv
.venv/Scripts/activate
pip install -e .
```

## Step 1: disease selection

Download the sources into `data/raw/` (not committed):

```bash
mkdir -p data/raw && cd data/raw
curl -LO https://www.orphadata.com/data/xml/en_product1.xml
curl -LO https://www.orphadata.com/data/xml/en_product4.xml
curl -LO https://www.orphadata.com/data/xml/en_product9_ages.xml
curl -LO https://purl.obolibrary.org/obo/hp.obo
cd ../..
python scripts/select_diseases.py
```

Filters, in order:

| Filter | Rule |
|---|---|
| Disorder type | Disease, Clinical syndrome or Biological anomaly (malformation syndromes and groups are excluded) |
| Phenotypes | at least 10 HPO annotations with a non-zero frequency |
| Lab signal | at least 2 lab-detectable HPO terms (descendants of HP:0001939 or HP:0001871) with summed frequency of at least 1.5 |
| ICD-10 | at least one validated ICD-10 mapping (E or NTBT), so MIMIC-IV patients can be labelled |
| Chapter | not only infections (A, B) or pregnancy (O) |
| Onset | not exclusively antenatal or neonatal (MIMIC-IV has adults only) |
| Similarity | cosine similarity of frequency-weighted phenotype profiles below 0.8 to every already selected disease |

Ranking: diseases with an exact ICD-10 code that no other Orphanet disorder uses come first, then by lab weight, then by phenotype count. The top 150 are kept.

Outputs in `data/processed/`:

| File | Content |
|---|---|
| `selected_diseases.csv` | selected diseases with ICD-10 codes, onset, inheritance |
| `disease_phenotypes.csv` | disease to HPO term with frequency and lab flag |
| `selection_report.json` | source versions, parameters, filter funnel, dropped duplicates |
| `activate_selected_diseases.sql` | marks the selected diseases active in the EVIDEA database |

## Step 2: MIMIC-IV patients from discharge notes

Requires the MIMIC-IV-Note module (credentialed PhysioNet access):

```bash
python scripts/count_mimic_notes.py --notes <path-to>/mimic-iv-note-deidentified-free-text-clinical-notes-2.2/note
```

The script searches the Discharge Diagnosis section of every discharge note for the names and synonyms of the selected diseases (from `en_product1.xml`). Terms shorter than 6 characters, single-word acronyms and terms shared by several selected diseases are not counted. Outputs go to `data/mimic/` (gitignored):

| File | Content |
|---|---|
| `note_matches.csv` | note, patient, admission and matched disease |
| `note_counts.csv` | patients and admissions per disease |
| `note_summary.json` | totals and number of diseases with at least 1, 5, 10, 30, 100 patients |

## Step 3: MIMIC-IV patients from ICD-10 codes

Requires the MIMIC-IV `hosp` module (`diagnoses_icd`, `patients`). Tables can be `.csv.gz`, `.csv`, or a folder `<name>.csv/<name>.csv`:

```bash
python scripts/count_mimic_icd.py --hosp <path-to>/hosp
```

A patient is labelled with a disease when an ICD-10 code of the admission starts with an exact Orphanet ICD-10 code of that disease (`icd10_exact`), or when step 2 found the disease in the discharge note. Broader NTBT mappings are only reported, because those ICD codes also cover other diseases. ICD-9 admissions have no Orphanet mapping and can only be labelled from notes. Outputs in `data/mimic/` (gitignored):

| File | Content |
|---|---|
| `cohort.csv` | patient, admission, disease, label source, gender, age |
| `icd_counts.csv` | patients per disease by source: exact ICD, note, both, any, broad ICD |
| `icd_summary.json` | totals, diseases with enough patients for validation (`--min-patients`, default 10) |

## Step 4: lab events for the cohort

Requires `labevents` and `d_labitems` from the MIMIC-IV `hosp` module and `cohort.csv` from step 3:

```bash
python scripts/extract_mimic_labs.py --hosp <path-to>/hosp
```

One streaming pass over `labevents` keeps the events of every labelled patient and of a random control sample of unlabelled patients with at least one ICD-10 coded admission, so that cases and controls come from the same inpatient population (`--controls`, default 10000, `--seed`, default 42). Events without a value are dropped, free-text comments are not copied. Outputs in `data/mimic/` (gitignored):

| File | Content |
|---|---|
| `controls.csv` | control patients |
| `labs.csv.gz` | patient, admission, item, time, value, unit, reference range, abnormal flag |
| `lab_items.csv` | every lab item with label, numeric share and coverage among cases and controls |
| `labs_summary.json` | row counts, patients with labs, number of items by case coverage |

## Data licences

Orphadata is licensed under CC BY 4.0 (Orphanet, INSERM). HPO is free to use with attribution (hpo.jax.org). MIMIC-IV data is covered by the PhysioNet credentialed data use agreement: it never goes into git, external APIs or shared notebooks.
