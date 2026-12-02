# Model card: evidea-gbm

| | |
|---|---|
| Model | `evidea-gbm`, version `1.0.0+202612012040` |
| Trained | 2026-12-01, scikit-learn 1.9.1, seed 42 |
| Type | 23 one-vs-rest gradient boosting classifiers with Platt calibration |
| Input | Lab results of a clinical case, age, sex |
| Output | Up to 5 ranked rare disease hypotheses, a calibrated score and a SHAP explanation for each |
| Code | [`ml/`](../ml/README.md) (training), [`trained.py`](../backend/app/src/evidea/modules/predictions/trained.py) (inference) |

## Intended use

EVIDEA suggests rare diseases that a clinician may not have considered, based on routine lab tests. The model ranks the diseases it knows and shows which lab values support each one.

It is decision support for clinicians only. It does not make a diagnosis, does not rule a disease out, and must not be used without a clinician. A low score does not mean the patient does not have the disease, and a disease the model does not know is never suggested.

## Diseases

The candidate list comes from Orphanet (Orphadata product 1, 4 and 9, version 1.3.42 / 4.1.8) and the Human Phenotype Ontology (release 2026-09-01). Of 4,357 annotated Orphanet disorders, 150 were selected:

| Filter | Disorders left |
|---|---|
| Annotated with HPO phenotypes | 4,357 |
| Disease, clinical syndrome or biological anomaly | 2,426 |
| At least 10 phenotypes | 2,055 |
| At least 2 lab-detectable phenotypes with summed frequency ≥ 1.5 | 720 |
| Validated ICD-10 mapping | 681 |
| Not only infection or pregnancy chapters | 661 |
| Not only antenatal or neonatal onset | 620 |
| Top 150, phenotype similarity below 0.8 to every selected disease | 150 |

A disease gets a model only when the training data has at least 15 patients with it. 23 of the 150 diseases pass this threshold; the other 127 are active in the catalogue but never scored.

## Training data

MIMIC-IV (hosp module) and MIMIC-IV-Note, used under the PhysioNet credentialed data use agreement. No MIMIC-IV data is stored in the repository or the EVIDEA database.

- **Cases.** A patient is labelled with a disease when an admission has an ICD-10 code that starts with the exact Orphanet ICD-10 code of the disease, or when the discharge diagnosis section of a discharge note names it. 3,523 patients were labelled; 3,360 of them have one of the 23 modelled diseases.
- **Controls.** 10,000 randomly sampled patients with at least one ICD-10 coded admission and none of the selected diseases.
- **One row per patient.** For a case, the earliest labelled admission with lab results; for a control, a random ICD-10 coded admission. 12,094 rows in total.
- **Features.** 46 lab tests that are numeric and measured in at least half of the cases and of the controls. Each test gives four features within the admission: first, last, minimum and maximum value. Age and sex are added, 186 features in total. Missing values stay missing; the model handles them natively.

## Model

For each disease a `HistGradientBoostingClassifier` (300 iterations, learning rate 0.05, 15 leaves, balanced class weights) separates its patients from all other rows.

Balanced class weights push the raw scores away from the real share of patients with the disease, differently for each disease. Each disease model is therefore followed by a Platt calibration: a logistic regression from the out-of-fold log-odds to the label. The calibrated score is a probability for the training population and can be compared between diseases.

## Evaluation

Stratified 5-fold cross-validation: every patient is scored by models that never saw them. The calibration is evaluated with a nested cross-validation on the out-of-fold scores. Results below are for ICD-10 coded admissions (2,581 cases), because the controls come only from the ICD-10 years.

| Metric | Value |
|---|---|
| Macro ROC AUC | 0.79 |
| Macro average precision | 0.17 |
| Brier score, raw → calibrated | 0.0080 → 0.0068 |
| True disease ranked 1st among the 23 | 66% |
| True disease in the top 3 | 80% |
| True disease in the top 5 | 87% |

The ranking metrics are measured only on patients who have one of the 23 diseases. They show how well the model tells these diseases apart, not how well it tells a sick patient from a healthy one; for that, see ROC AUC and average precision.

| Disease | Patients | ROC AUC | Average precision | Prevalence |
|---|---|---|---|---|
| Essential thrombocythemia | 1,222 | 0.95 | 0.750 | 0.1035 |
| Multiple myeloma | 785 | 0.88 | 0.416 | 0.0412 |
| Primary biliary cholangitis | 188 | 0.83 | 0.111 | 0.0120 |
| Chronic myeloid leukemia | 181 | 0.77 | 0.400 | 0.0114 |
| Polycythemia vera | 174 | 0.87 | 0.315 | 0.0152 |
| Giant cell arteritis | 171 | 0.81 | 0.065 | 0.0045 |
| Acute liver failure | 166 | 0.94 | 0.361 | 0.0061 |
| Budd-Chiari syndrome | 93 | 0.85 | 0.107 | 0.0077 |
| Granulomatosis with polyangiitis | 67 | 0.71 | 0.025 | 0.0051 |
| Waldenström macroglobulinemia | 58 | 0.77 | 0.037 | 0.0051 |
| Sweet syndrome | 55 | 0.81 | 0.097 | 0.0035 |
| MALT lymphoma | 53 | 0.59 | 0.006 | 0.0038 |
| Acute promyelocytic leukemia | 47 | 0.96 | 0.718 | 0.0023 |
| Microscopic polyangiitis | 27 | 0.85 | 0.062 | 0.0020 |
| Eosinophilic granulomatosis with polyangiitis | 26 | 0.60 | 0.011 | 0.0023 |
| Adult-onset Still disease | 25 | 0.84 | 0.050 | 0.0020 |
| Systemic-onset juvenile idiopathic arthritis | 24 | 0.65 | 0.005 | 0.0014 |
| Takayasu arteritis | 23 | 0.56 | 0.006 | 0.0020 |
| Neuroleptic malignant syndrome | 23 | 0.82 | 0.098 | 0.0011 |
| Hereditary spherocytosis | 20 | 0.80 | 0.011 | 0.0016 |
| Behçet disease | 17 | 0.55 | 0.002 | 0.0014 |
| Acute monoblastic/monocytic leukemia | 16 | 0.92 | 0.193 | 0.0013 |
| Herpes simplex virus encephalitis | 15 | 0.77 | 0.013 | 0.0005 |

Patients are counted over all admissions; the other columns are for ICD-10 coded admissions. Average precision should be compared with the prevalence, which is its chance level.

How to read the table:

- Myeloproliferative and haematological diseases (essential thrombocythemia, polycythemia vera, leukaemias) score high partly because the diagnosis itself rests on blood counts. The model finds what a haematologist would see in the same values.
- Takayasu arteritis, Behçet disease, MALT lymphoma and eosinophilic granulomatosis with polyangiitis are close to chance (ROC AUC 0.55–0.60): routine labs carry little signal for them. Their hypotheses should be treated as noise.
- Diseases with fewer than 30 patients have wide uncertainty; a few patients more or less change their metrics noticeably.

## Inference in EVIDEA

- **Lab window.** The model was trained on a single admission, while an EVIDEA case links all lab reports of the patient. The worker takes the results collected within 7 days before the most recent one and computes first, last, minimum and maximum from them. Older results are shown to the clinician but not used by the model.
- **Units.** Lab values must be in the catalogue units, which are the MIMIC-IV units (for example creatinine in mg/dL, glucose in mg/dL, cell counts in 10^9/L). Values in other units are ignored.
- **Unsupported input.** A case without any of the 46 lab tests in the window is reported as unsupported instead of being scored.
- **Version check.** The worker refuses to load a model trained with another scikit-learn version.

## Explanations

Every hypothesis has a SHAP explanation computed with exact TreeSHAP (`shap.TreeExplainer`). The contributions are in calibrated log-odds: the calibration is linear in log-odds, so the base value plus all contributions equals the log-odds of the shown score.

- The four features of a lab test are summed into one contribution, shown with the last value in the window.
- Age and sex are shown as clinical features.
- Tests that were not measured also influence the score; their summed contribution is stored as `missingLabsShapValue`.
- A positive contribution raises the score of the disease, a negative one lowers it. The summary names the three values that raise it most.

Contributions describe the model, not the disease: they show which values the model relied on, not what causes the disease. LIME is not provided, because TreeSHAP is exact for tree models, while LIME is an approximation that changes between runs.

## Limitations

- **Population.** MIMIC-IV covers adult inpatients and emergency patients of one hospital in Boston, USA. The model has not been validated on outpatients, children or other hospitals and countries.
- **Prevalence.** About a quarter of the training rows have one of the 23 diseases, far more than in any real clinic. Calibrated scores are probabilities for this population and overestimate the real probability elsewhere.
- **Labels.** ICD codes and discharge notes are noisy: some cases are wrong, some patients with a disease are labelled as controls. Patients labelled only from notes may come from the ICD-9 years, when lab practice differed.
- **Coverage.** Only 23 of the 150 selected diseases have a model. Patients with any other disease will get hypotheses from the 23 known ones.
- **Timing.** The model sees one moment of a patient (up to 7 days), not the course of the disease over months or years.
- **Labs only.** Symptoms, anamnesis, vital signs and genetics are collected by EVIDEA but not used by this model.
- **Demo data.** The demo lab history is generated by formula and does not resemble MIMIC-IV patients; scores on demo patients are not meaningful.

## Reproducing

The full pipeline, its parameters and outputs are described in [`ml/README.md`](../ml/README.md). With the source data in place:

```bash
cd ml
python scripts/select_diseases.py
python scripts/count_mimic_notes.py --notes <mimic-iv-note>/note
python scripts/count_mimic_icd.py --hosp <mimic-iv>/hosp
python scripts/extract_mimic_labs.py --hosp <mimic-iv>/hosp
python scripts/build_features.py --hosp <mimic-iv>/hosp
python scripts/train_model.py
python scripts/export_model.py
```

Training takes about 50 minutes on a laptop CPU. `train_model.py` writes all metrics to `ml/artifacts/metrics.json` and `metrics_by_disease.csv`; `export_model.py` writes the model for the worker and the SQL that registers it.
