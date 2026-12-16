# EVIDEA ML

Data preparation, training and explanations for the EVIDEA rare disease models.

## Setup

```bash
cd ml
python -m venv .venv
.venv/Scripts/activate
pip install -e .
```

## Tests

```bash
pip install -e ".[dev]"
ruff check .
pytest --cov
```

The tests use synthetic data and small XML, OBO and CSV fixtures, so they run without MIMIC-IV or Orphadata. CI runs them on every push and fails below 70% coverage of `src/evidea_ml`.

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

## Step 5: admission features

```bash
python scripts/build_features.py --hosp <path-to>/hosp
```

One row per patient. For a labelled patient it is the earliest labelled admission with lab results, for a control patient a random ICD-10 coded admission (`--seed`). The labels are every selected disease the patient was ever labelled with. Only lab results that belong to the admission are used.

Lab items are kept when they are numeric (`--numeric`, default 0.9) and present in at least half of cases and of controls (`--coverage`, default 0.5). Hemolysis, lipemia and icterus indices are excluded, because they describe the sample, not the patient. Each item gives its first, last, minimum and maximum value in the admission; missing values stay empty. Whether a test was ordered is not a feature. Gender and age at the first lab of the admission are added.

Outputs in `data/mimic/` (gitignored):

| File | Content |
|---|---|
| `features.csv` | patient, admission, labels, label sources, `admission_icd10`, gender, age, lab features |
| `feature_items.csv` | lab items used as features |
| `features_summary.json` | counts, patients per disease |

`admission_icd10` marks admissions coded with ICD-10. Model quality is also reported on these admissions only, because lab practice changed between the ICD-9 and ICD-10 years and controls come only from ICD-10 years.

## Step 6: training, validation and test

```bash
python scripts/train_model.py
```

One gradient boosting classifier (`HistGradientBoostingClassifier`, balanced class weights, missing values handled natively, no early stopping) per disease with at least `--min-patients` (default 15) patients, trained one-vs-rest against all other patients.

The rows are split once, stratified by the rarest modelled disease of each patient:

| Part | Share | Used for |
|---|---|---|
| Training set | 80% | stratified `--folds`-fold cross-validation (default 5): every training patient is scored by models that did not see them. These out-of-fold scores are the **validation** results, fit the calibration and choose the decision thresholds. The final models are then trained on the whole training set |
| Test set | `--test-size` (default 20%) | scored once by the final models. Nothing is tuned on it |

The deployed model is exactly the model evaluated on the test set.

Balanced class weights make the raw scores much higher than the real share of patients with the disease, and the scores of different diseases are not comparable. Each disease therefore gets a Platt calibration: a logistic regression from the out-of-fold log-odds to the label. Its validation quality is measured with a nested cross-validation of the calibration itself; the stored calibration is fitted on all out-of-fold scores and applied unchanged to the test set. Calibrated scores are probabilities for the training population (inpatients, about a quarter of them with one of the diseases), not for the general population.

For precision, recall, F1 and confusion matrices every disease gets a decision threshold: the calibrated score that maximises F1 on the validation scores. Alert thresholds favour recall: `export_model.py` reads the validation scores from `scores.npz` and chooses, per disease, the threshold that maximises F2 (`--alert-beta 2`). It stores the threshold of every disease whose validation ROC AUC (all patients) is at least 0.75 (`--min-alert-roc-auc`) in the model's `eval_metrics`, and the API marks each hypothesis as above or below it. The other diseases are listed as `weak_signal` and get no alert threshold: their optimal threshold is close to the prevalence, so it would flag almost every patient.

Metrics are reported for validation and test, each for all patients and for ICD-10 coded admissions only:

| Metric | Meaning |
|---|---|
| ROC AUC | how well a disease model separates its patients from everyone else, 0.5 is chance |
| Average precision | precision over recall; compare with the disease prevalence, which is the chance level |
| Precision, recall, F1 | at the validation threshold, with the confusion matrix counts (tp, fp, fn, tn) |
| top-k | share of labelled patients whose true disease is among the k highest scored diseases, for raw and calibrated scores |
| Brier score | mean squared error of the score as a probability, lower is better; raw and calibrated |
| mean score | mean raw and calibrated score; a calibrated model is close to the prevalence |

During cross-validation the ROC AUC is also recorded after 10, 25, 50, 100, 150, 200, 250 and 300 boosting iterations on the training and validation folds, to check the number of iterations.

Outputs in `artifacts/` (gitignored):

| File | Content |
|---|---|
| `model.joblib` | feature names, diseases, one fitted model and its calibration (slope, intercept) per disease |
| `metrics.json` | split sizes, hyperparameters, per-fold and per-iteration ROC AUC, validation and test metrics for both subsets |
| `metrics_by_disease.csv` | per-disease metrics by split and subset |
| `scores.npz` | raw and calibrated scores of every row (out-of-fold for training rows), labels, split indices, thresholds |

## Step 6a: learning curve, ablation and figures

```bash
pip install -e ".[report]"
python scripts/learning_curve.py
python scripts/ablation.py
python scripts/evaluate_model.py
```

| Script | What it does | Output |
|---|---|---|
| `learning_curve.py` | splits the training set into 80% fit and 20% validation, trains on 10, 25, 50, 75 and 100% of the fit part and measures macro ROC AUC on both | `artifacts/learning_curve.json` |
| `ablation.py` | 3-fold cross-validation on the training set for each preprocessing variant: deployed setup, standard scaling, median imputation, last value only, no class weights | `artifacts/ablation.json` |
| `evaluate_model.py` | draws the figures of the report from `metrics.json`, `scores.npz` and `learning_curve.json` | `docs/figures/*.png` |

The figures contain only aggregated results, no MIMIC-IV rows.

## Step 7: lab mapping to the EVIDEA catalogue

The model is trained on MIMIC-IV lab item ids, EVIDEA stores lab results by `lab_analytes.code`. The mapping is kept by hand:

| File | Content |
|---|---|
| `data/reference/lab_panels.csv` | EVIDEA panels and their categories |
| `data/mimic/lab_mapping.csv` | MIMIC-IV item id, label and unit to EVIDEA analyte code, name, panel and unit; gitignored because it repeats MIMIC-IV `d_labitems` |

Every EVIDEA unit is numerically equal to the MIMIC-IV unit (`K/uL` = `10^9/L`, `m/uL` = `10^12/L`, `mEq/L` = `mmol/L` for monovalent ions, `IU/L` = `U/L`), so values need no conversion. Lab results entered in other units must be converted before they reach the model.

```bash
python scripts/build_lab_catalog.py
```

The script checks that codes and item ids are unique, that panels exist, and that every lab item of `data/mimic/feature_items.csv` is mapped (skipped when the file is absent). It writes `backend/db/seeds/lab_catalog.sql`, which adds the missing categories, panels and analytes to the EVIDEA database and leaves existing ones unchanged.

## Step 8: export for the EVIDEA worker

```bash
python scripts/export_model.py
```

Renames the lab features from MIMIC-IV item ids to EVIDEA analyte codes (`51222_min` becomes `HGB_min`), so the backend never sees MIMIC-IV ids. Outputs in `artifacts/` (gitignored):

| File | Content |
|---|---|
| `evidea_model.joblib` | name, version, scikit-learn version, feature names, unit of every lab code, one model and its calibration per disease |
| `register_model.sql` | adds the model to `model_versions` with its test set metrics on ICD-10 coded admissions and its alert thresholds, and makes it the active model (running it again updates the metrics and thresholds); adds or activates every disease the model scores, with name, ICD-10 code and inheritance from `selected_diseases.csv` |

Apply it as the database owner after `demo_seed.sql`, which activates the demo stub again:

```bash
psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -f artifacts/register_model.sql
```

Other active diseases stay active but get no score from the model.

The worker uses the model when `MODEL_PATH` points to `evidea_model.joblib`, otherwise the demo stub. The backend must have the same scikit-learn version as the training environment, the worker refuses to start otherwise.

At prediction time the worker takes the lab results of the case collected within 7 days before the most recent one, because the model was trained on a single admission. Values with a unit other than the catalogue unit are ignored. A case without such lab results is reported as unsupported. Only active diseases that the model knows are scored.

The score of a hypothesis is the calibrated probability. Every hypothesis gets a SHAP explanation (exact TreeSHAP, `shap.TreeExplainer`) in calibrated log-odds: calibration is linear in log-odds, so the contributions are scaled by its slope. The four features of an analyte (first, last, min, max) are summed into one contribution and shown with the last value in the window; age and sex are listed separately. Contributions of analytes that were not measured are summed into `missingLabsShapValue`, so `baseValue` plus all contributions equals the model output. The summary names the three values that raise the score most.

## Data licences

Orphadata is licensed under CC BY 4.0 (Orphanet, INSERM). HPO is free to use with attribution (hpo.jax.org). MIMIC-IV data is covered by the PhysioNet credentialed data use agreement: it never goes into git, external APIs or shared notebooks.
