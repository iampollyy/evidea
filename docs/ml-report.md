# EVIDEA machine learning report

This report describes the model behind EVIDEA's rare disease hypotheses: the data, how it was prepared, how the model was chosen, trained and evaluated, and how to use it. The [model card](model-card.md) is the short version for clinicians; the [ML README](../ml/README.md) lists every command and output file.

| | |
|---|---|
| Task | Multi-label classification: for each of 23 rare diseases, the probability that an inpatient admission belongs to a patient with that disease |
| Input | Routine lab results of one admission (46 tests), age, sex |
| Model | 23 one-vs-rest `HistGradientBoostingClassifier` models (scikit-learn 1.9.1) with Platt calibration |
| Data | MIMIC-IV and MIMIC-IV-Note, 12,094 patients, 186 features |
| Split | 80% training (5-fold cross-validation as validation), 20% held-out test set |
| Test result | Macro ROC AUC 0.82, true disease ranked first for 67% of patients and in the top 5 for 89% (ICD-10 coded admissions) |
| Interface | EVIDEA web app and REST API; a background worker scores cases and stores ranked hypotheses with SHAP explanations |

## 1. Problem

Rare diseases take years to diagnose, partly because a clinician rarely sees the same rare disease twice. Many of them leave traces in routine blood tests long before the diagnosis. EVIDEA ranks the rare diseases that the lab results of a case resemble, so the clinician can consider diseases they would not have thought of. The model is decision support: it never diagnoses and never rules a disease out.

The task is framed as one binary classifier per disease rather than one multi-class model, because:

- a patient can have more than one of the diseases (111 patients in the data do);
- most patients have none of them, and "none" is not a disease the app should rank;
- each disease gets its own calibrated probability, which the app shows to the clinician.

## 2. Data

### 2.1 Sources and why they were chosen

| Source | What it gives | Licence |
|---|---|---|
| [Orphadata](https://www.orphadata.com) products 1, 4, 9 (v1.3.42) | rare disease list, ICD-10 mappings, phenotype frequencies, onset age | CC BY 4.0 |
| [Human Phenotype Ontology](https://hpo.jax.org) (2026-09-01) | which phenotypes are lab findings | free with attribution |
| [MIMIC-IV](https://physionet.org/content/mimiciv/) `hosp` module | diagnoses, lab events and demographics of several hundred thousand patients of Beth Israel Deaconess Medical Center, Boston | PhysioNet credentialed licence |
| [MIMIC-IV-Note 2.2](https://physionet.org/content/mimic-iv-note/) | discharge summaries | PhysioNet credentialed licence |

Rare disease cohorts are small by definition, and public rare disease datasets rarely contain routine lab values together with a confirmed diagnosis. MIMIC-IV is the largest openly available (after credentialing) hospital database that has both: every lab event of every admission and the ICD codes of the admission. Orphadata gives the standard definition of which diseases are rare and how they map to ICD-10, and HPO tells which of their phenotypes a lab test can detect.

MIMIC-IV data is never committed to git or sent to external services. The repository contains only the code, the Orphadata-derived disease list and aggregated results.

### 2.2 Disease selection

Of 4,357 Orphanet disorders with phenotype annotations, 150 were selected: real diseases (not groups), with at least 10 phenotypes, at least 2 lab-detectable phenotypes, a validated ICD-10 mapping, not only infections or pregnancy, onset not only before birth or in newborns (MIMIC-IV has adults only), and phenotype profiles that differ from each other (cosine similarity below 0.8). The full funnel is in the [model card](model-card.md#diseases). A disease gets a model only when at least 15 patients have it; 23 of the 150 qualify.

### 2.3 Labels

A patient has a disease when an admission has an ICD-10 code starting with the exact Orphanet code of the disease, or when the discharge diagnosis section of a discharge note names the disease or one of its synonyms. 3,360 patients have at least one of the 23 modelled diseases. Controls are 10,000 random patients with at least one ICD-10 coded admission and none of the 150 selected diseases.

### 2.4 The dataset

One row per patient: for a case, the earliest labelled admission that has lab results; for a control, a random ICD-10 coded admission.

| | |
|---|---|
| Rows (patients) | 12,094 |
| Patients with a modelled disease | 3,360 (28%), 111 of them with two or more |
| Rows without a modelled disease | 8,734: 8,641 controls and 93 patients with one of the 127 diseases that have no model |
| Features | 186: 46 lab tests × 4 statistics, age, sex |
| Missing lab values | 31% of all lab cells; per feature from 2% to 74% |
| Men | 48% (cases 48%, controls 48%) |
| Median age | 65 (cases 67, controls 63) |
| Rows from ICD-10 coded admissions | 11,288 |

Disease sizes are very uneven: essential thrombocythemia has 1,222 patients, herpes simplex encephalitis 15. Prevalence in the data ranges from 10% to 0.1%. This drives most of the choices below.

### 2.5 Train, validation and test split

```mermaid
flowchart LR
    all[12,094 patients] --> train[Training set<br/>9,675 patients, 80%]
    all --> test[Test set<br/>2,419 patients, 20%<br/>scored once at the end]
    train --> cv[5-fold cross-validation<br/>validation scores for every training patient]
    cv --> cal[Platt calibration<br/>decision thresholds]
    train --> final[Final models<br/>trained on the whole training set]
    final --> test
```

- **Patient-level split.** Each patient has exactly one row, so the same patient can never be in two parts. This rules out the most common leak in clinical data, where admissions of one patient end up both in training and in test.
- **Stratified.** The split is stratified by the rarest modelled disease of each patient (controls form one stratum), so every disease has the same share of patients in every part. Strata with fewer than 10 patients are merged with the controls.
- **Validation = cross-validation.** With 12 to 936 training patients per disease, a single validation split would leave 2–3 patients of a rare disease in it. Five-fold cross-validation scores every training patient once by models that did not see them, which uses all of them for validation.
- **Test is used once.** Calibration, thresholds and every other decision use only the training set. The test set is scored once, by exactly the models that are deployed.

## 3. Preprocessing

Each step, why it is there and what it does to model quality. Where a step can be switched off, its effect on quality was measured in an ablation study (section 3.7); the other steps are justified by what they prevent.

### 3.1 Cleaning

| Step | Why |
|---|---|
| Lab events without a numeric value are dropped; free-text comments are never copied | the model takes numbers; comments may contain identifying text |
| Lab items with less than 90% numeric values are excluded | items like "positive / negative" or titres are not continuous measurements |
| Hemolysis, lipemia and icterus indices are excluded | they describe the blood sample, not the patient |
| Only lab results of the selected admission are used | the label describes one admission; values from years later would leak the course of the disease |
| Values with a unit other than the catalogue unit are ignored at inference time | MIMIC-IV values come in one unit per item; a different unit would put the value on another scale |
| Patients without any lab results in the admission are dropped (70 cases) | there is nothing to predict from |

### 3.2 Feature extraction

Each of the 46 lab tests gives four features in the admission: **first, last, minimum and maximum** value. A disease can show in the admission value (first), in where the patient ended up (last), or in an extreme value that only one measurement caught (min, max). Age at the first lab of the admission and sex are added.

Whether a test was ordered at all is deliberately **not** a feature: the ordering pattern reflects what the doctor already suspected, so it would leak the diagnosis and would not transfer to another hospital.

### 3.3 Feature selection

976 lab items appear in the cohort. An item is kept when it is numeric (see above) and measured in at least half of the cases **and** half of the controls in their admission. 46 items pass.

The rule is applied to both groups because a test that is only measured in cases (for example a serum protein electrophoresis for myeloma) would let the model learn "this test was ordered" instead of "this value is abnormal". Coverage of 50% also keeps the number of features moderate compared with the 12–936 positive patients per disease.

### 3.4 Encoding

| Variable | Encoding |
|---|---|
| Sex | one binary feature `gender_male` (1 male, 0 female) |
| Age | years, numeric |
| Lab statistics | numeric, in the MIMIC-IV unit of the item |
| Labels | multi-hot: one 0/1 column per disease |

No categorical feature has more than two values, so no one-hot or target encoding is needed.

### 3.5 Missing values

Missing lab values stay missing (`NaN`). `HistGradientBoostingClassifier` learns at every split which side missing values go to. Missingness here means "this test was not taken in the admission", which is information an imputed median would hide and would replace with a value the patient never had.

### 3.6 Scaling and normalisation

Features are **not** scaled. Gradient boosting with trees splits on thresholds, and `HistGradientBoostingClassifier` first bins every feature into at most 255 quantile bins. Any monotonic transformation of a feature, including standardisation or min-max scaling, gives the same bins, the same splits and the same predictions. Scaling matters for distance- or gradient-based models (logistic regression, k-NN, neural networks), not for trees.

### 3.7 Impact of the preprocessing choices

Five setups were compared with 3-fold cross-validation on the training set (the test set was not used). Each row changes one thing relative to the deployed setup.

| Variant | Features | Macro ROC AUC | Macro average precision | Top-1 | Change vs deployed |
|---|---|---|---|---|---|
| Deployed: first/last/min/max, missing values kept, balanced weights | 186 | 0.782 | 0.191 | 64.4% | |
| All features standardised (zero mean, unit variance) | 186 | 0.782 | 0.191 | 64.4% | none, identical to the 4th decimal |
| Missing values replaced by the training median | 186 | 0.786 | 0.190 | 64.4% | +0.004 AUC, −0.001 AP, within noise |
| Only the last value of each test | 48 | 0.769 | 0.160 | 61.6% | −0.013 AUC, −0.031 AP, −2.8 points top-1 |
| No class weights | 186 | 0.789 | 0.196 | 64.5% | +0.007 AUC, +0.004 AP, same top-1 |

The standard deviation of macro ROC AUC between folds is 0.004–0.015, so differences below about 0.01 are not meaningful.

- **Scaling** changes nothing, as expected for histogram-based trees. It is left out because it adds a step that has to be repeated exactly at inference time without any gain.
- **Median imputation** gives the same quality within noise. Native missing-value handling is kept because it needs no fitted imputer at inference time, and an imputed value would show up in SHAP explanations as a lab value the patient never had.
- **First, minimum and maximum values** clearly help: dropping them costs 0.013 ROC AUC, 16% of the average precision and 2.8 points of top-1. The extreme value of an admission carries signal that the last value alone misses.
- **Class weights** do not improve the ranking: the unweighted model is slightly better in ROC AUC and average precision, by about one fold standard deviation, with the same top-1. See the hyperparameter table for why the weights are kept for now.

## 4. Model

### 4.1 Why gradient boosting

Lab data is tabular, has many missing values, has features on very different scales, and the relationships are non-linear (a value can be abnormal in both directions). Gradient-boosted trees handle all of this without imputation or scaling and are the strongest general-purpose model family for tabular data of this size. `HistGradientBoostingClassifier` from scikit-learn is fast on 10,000 rows, handles missing values natively and works with exact TreeSHAP for explanations.

### 4.2 Architecture

For each disease *d*:

1. A `HistGradientBoostingClassifier` separates the patients with *d* from all other rows and outputs a raw probability *p*.
2. A Platt calibration turns it into the shown score: `score = sigmoid(a_d × logit(p) + b_d)`. The slope *a_d* and intercept *b_d* are a logistic regression fitted on the validation (out-of-fold) scores of the training set.

At prediction time all 23 models score the case, the active diseases are ranked by calibrated score, and the top 5 are stored with a SHAP explanation each.

### 4.3 Hyperparameters

No automatic search was run; the values follow from the data and were checked with the validation curves below.

| Parameter | Value | Default | Reason |
|---|---|---|---|
| `learning_rate` | 0.05 | 0.1 | smaller steps give smoother, more stable models when a disease has only 12–50 positive patients |
| `max_iter` | 300 | 100 | with the smaller learning rate more iterations are needed; validation AUC reaches its plateau at about 150 and does not drop until 300 (figure below), so 300 is safe |
| `early_stopping` | off | on above 10,000 rows | early stopping holds out 10% of the training data; for a disease with 12 patients that is one patient, so the stopping point would be noise. It would also switch on or off depending on the row count, so cross-validation and final models would be trained differently |
| `max_leaf_nodes` | 15 | 31 | smaller trees, fewer ways to memorise the few positive patients |
| `min_samples_leaf` | 20 | 20 | a leaf must cover at least 20 patients |
| `l2_regularization` | 1.0 | 0 | shrinks leaf values, further protection against overfitting rare classes |
| `class_weight` | balanced | none | chosen up front because positives are 0.1–10% of rows. The ablation (section 3.7) shows that it does **not** improve ranking quality here: the unweighted model is 0.007 ROC AUC better, about one fold standard deviation. The weights are kept in this version because the calibration, thresholds and explanations were validated with them; switching them off is the first candidate for the next model version. The calibration removes the score inflation the weights cause |
| Platt `C` | 10⁶ | 1 | practically no regularisation: the calibration has only two parameters per disease |
| `random_state` | 42 | | reproducibility |

![ROC AUC by boosting iteration](figures/iterations.png)

The training AUC is close to 1.0 from the first iterations: with 186 features and few positive patients, the trees can separate the training patients almost perfectly. What matters is that the validation AUC keeps rising until about 150 iterations and then stays flat instead of falling, so the extra iterations do not overfit in a way that costs quality. The band shows the spread over the five folds (± one standard deviation).

## 5. Evaluation

### 5.1 Metrics

| Metric | Why it is used here |
|---|---|
| ROC AUC per disease, macro average | threshold-free separation of patients with the disease from everyone else; 0.5 is chance |
| Average precision | more honest than ROC AUC when positives are rare; its chance level is the prevalence |
| Precision, recall, F1 | at a threshold per disease that maximises F1 on the validation scores, then applied unchanged to the test set |
| Top-1, top-3, top-5 | how EVIDEA is used: is the true disease among the first hypotheses shown? Measured on patients with a modelled disease |
| Brier score | quality of the score as a probability, before and after calibration |

Accuracy is not reported: with 90–99.9% negatives per disease, predicting "no" everywhere already gives about 90% accuracy or more.

All results are given for ICD-10 coded admissions unless stated otherwise. Controls come only from ICD-10 years; cases from ICD-9 years would differ from controls in lab practice as well as in disease, which would flatter the model.

### 5.2 Validation and test results

| Metric | Validation (5-fold CV, 9,037 rows) | Test (2,251 rows) |
|---|---|---|
| Macro ROC AUC | 0.785 (per fold 0.74–0.83) | 0.817 |
| Macro average precision | 0.153 | 0.216 |
| Macro precision / recall / F1 | 0.22 / 0.24 / 0.19 | 0.21 / 0.28 / 0.20 |
| Brier score, raw → calibrated | 0.0078 → 0.0069 | 0.0081 → 0.0069 |
| True disease ranked 1st | 65% | 67% |
| True disease in the top 3 | 79% | 82% |
| True disease in the top 5 | 85% | 89% |

The test results are slightly better than validation. Over the 22 diseases present in both, validation macro ROC AUC is 0.790 and test 0.817, which is within the spread between folds (0.74–0.83). The learning curve (section 5.4) is flat at this size, so the larger training set of the final models explains little of it; the main reason is that the test set has very few patients of the rare diseases, whose AUC then swings in both directions. The test result confirms that the model does not overfit the validation procedure; the validation numbers are the more conservative estimate.

![ROC AUC by disease](figures/auc_by_disease.png)

Per disease, validation and test agree well for diseases with more than 50 training patients. For the rarest diseases the test set holds only 3–5 patients, and one patient more or less moves the AUC by 0.1 or more: Behçet disease goes from 0.47 in validation to 0.86 on 3 test patients. Validation, which uses all training patients, is the more reliable estimate for them.

| Disease | Training patients | Test patients | ROC AUC val / test | Average precision test | Prevalence | Precision / recall / F1 test |
|---|---|---|---|---|---|---|
| Essential thrombocythemia | 936 | 232 | 0.94 / 0.95 | 0.724 | 0.1031 | 0.61 / 0.81 / 0.70 |
| Multiple myeloma | 369 | 96 | 0.87 / 0.88 | 0.478 | 0.0426 | 0.51 / 0.47 / 0.49 |
| Polycythemia vera | 139 | 33 | 0.83 / 0.87 | 0.341 | 0.0147 | 0.27 / 0.42 / 0.33 |
| Primary biliary cholangitis | 112 | 24 | 0.82 / 0.89 | 0.181 | 0.0107 | 0.17 / 0.33 / 0.23 |
| Chronic myeloid leukemia | 103 | 26 | 0.80 / 0.78 | 0.466 | 0.0116 | 0.79 / 0.42 / 0.55 |
| Budd-Chiari syndrome | 71 | 16 | 0.86 / 0.82 | 0.053 | 0.0071 | 0.05 / 0.06 / 0.05 |
| Acute liver failure | 58 | 11 | 0.95 / 0.93 | 0.351 | 0.0049 | 0.40 / 0.18 / 0.25 |
| Waldenström macroglobulinemia | 47 | 11 | 0.76 / 0.75 | 0.028 | 0.0049 | 0.04 / 0.09 / 0.06 |
| Granulomatosis with polyangiitis | 47 | 11 | 0.65 / 0.87 | 0.082 | 0.0049 | 0.13 / 0.18 / 0.15 |
| Giant cell arteritis | 43 | 8 | 0.77 / 0.77 | 0.016 | 0.0036 | 0.00 / 0.00 / 0.00 |
| MALT lymphoma | 34 | 9 | 0.66 / 0.65 | 0.010 | 0.0040 | 0.01 / 0.11 / 0.01 |
| Sweet syndrome | 33 | 7 | 0.81 / 0.88 | 0.239 | 0.0031 | 0.20 / 0.57 / 0.30 |
| Eosinophilic granulomatosis with polyangiitis | 21 | 5 | 0.60 / 0.74 | 0.011 | 0.0022 | 0.01 / 0.40 / 0.02 |
| Microscopic polyangiitis | 20 | 3 | 0.87 / 0.84 | 0.096 | 0.0013 | 0.12 / 0.67 / 0.20 |
| Acute promyelocytic leukemia | 19 | 7 | 1.00 / 0.86 | 0.822 | 0.0031 | 1.00 / 0.57 / 0.73 |
| Takayasu arteritis | 18 | 5 | 0.60 / 0.63 | 0.014 | 0.0022 | 0.00 / 0.40 / 0.01 |
| Adult-onset Still disease | 18 | 5 | 0.80 / 0.79 | 0.214 | 0.0022 | 0.04 / 0.20 / 0.07 |
| Hereditary spherocytosis | 14 | 4 | 0.88 / 0.73 | 0.004 | 0.0018 | 0.00 / 0.00 / 0.00 |
| Behçet disease | 13 | 3 | 0.47 / 0.86 | 0.009 | 0.0013 | 0.00 / 0.00 / 0.00 |
| Systemic-onset juvenile idiopathic arthritis | 13 | 3 | 0.65 / 0.71 | 0.016 | 0.0013 | 0.00 / 0.00 / 0.00 |
| Acute monoblastic/monocytic leukemia | 12 | 3 | 0.90 / 1.00 | 0.505 | 0.0013 | 0.33 / 0.33 / 0.33 |
| Neuroleptic malignant syndrome | 8 | 4 | 0.88 / 0.77 | 0.087 | 0.0018 | 0.00 / 0.00 / 0.00 |
| Herpes simplex virus encephalitis | 6 | 0 | 0.67 / – | – | – | – |

Patient counts are for ICD-10 coded admissions. Herpes simplex virus encephalitis has no ICD-10 coded patient in the test set.

Average precision should be read against the prevalence: for multiple myeloma 0.48 against 0.043 is 11 times chance.

![ROC and precision-recall curves](figures/roc_pr_curves.png)

### 5.3 Confusion matrices

![Confusion matrices for the six largest diseases](figures/confusion_by_disease.png)

Each disease model is a binary classifier. At the threshold chosen on validation, essential thrombocythemia is found in 81% of test patients with 61% precision. For smaller diseases precision drops quickly: even a good model produces many false positives when only 0.5% of patients have the disease. This is why EVIDEA shows a ranked list with probabilities instead of yes/no answers, and uses the thresholds only to mark the hypotheses worth a closer look (section 5.6).

![Top-1 confusion matrix](figures/confusion_top1.png)

The top-1 matrix shows, for test patients with exactly one modelled disease, which disease the model ranked first. The diagonal is strong for diseases with a clear blood count or liver signature: essential thrombocythemia (211 of 230), multiple myeloma (122 of 154), acute liver failure (26 of 32) and acute promyelocytic leukemia (7 of 9). Some errors are clinically plausible: polycythemia vera, a myeloproliferative neoplasm like essential thrombocythemia, is ranked as essential thrombocythemia in 8 of 33 cases, and 8 of 11 patients with Waldenström macroglobulinemia, another monoclonal protein disease, are ranked as multiple myeloma. The main weakness is that many smaller diseases are pulled towards the two largest classes: chronic myeloid leukemia, giant cell arteritis and most vasculitides are often ranked as multiple myeloma or essential thrombocythemia. Their models are trained on fewer patients and give less confident scores, so a large class wins the ranking. Over all 264 test patients with one of the 21 smaller diseases, the true disease is ranked first for 35%, in the top 3 for 64% and in the top 5 for 77%. This holds for diseases with about 30 or more test patients (chronic myeloid leukemia, giant cell arteritis, polycythemia vera and primary biliary cholangitis reach 85–100% in the top 5), but not for the rarest: for Behçet disease, Takayasu arteritis, eosinophilic granulomatosis with polyangiitis and hereditary spherocytosis none of the 2–5 test patients had their disease in the top 5.

### 5.4 Learning curve

![Learning curve](figures/learning_curve.png)

The training set was split again into 80% for fitting and 20% for validation, and the models were trained on 10, 25, 50, 75 and 100% of the fitting part.

| Training rows | 774 | 1,935 | 3,870 | 5,805 | 7,740 |
|---|---|---|---|---|---|
| Validation macro ROC AUC | 0.686 | 0.726 | 0.785 | 0.793 | 0.792 |
| Training macro ROC AUC | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |

Validation quality rises quickly up to about 4,000 rows and is flat from 5,800 rows on. More rows of the same kind would not improve the macro average much; most of it is driven by the large diseases, which already have enough patients. The rare diseases would still profit from more *patients with those diseases*, which the curve cannot show because it adds rows in the same proportions.

The training AUC is 1.0 at every size: the trees separate the training patients perfectly. The gap to validation (about 0.2) is the price of fitting models for diseases with a dozen positive patients; the regularisation in the hyperparameters keeps it from hurting validation quality, which does not drop as the model grows (section 4.3).

### 5.5 Calibration

![Calibration curve](figures/calibration.png)

Balanced class weights make raw scores far too high: patients with raw scores around 0.2 have the disease in only 12% of cases, and at the low end the raw scores are too low. After Platt calibration the points follow the diagonal, and the Brier score drops from 0.0081 to 0.0069 on the test set. The calibrated scores are probabilities for this inpatient population, where 28% have one of the diseases; in a general clinic they would overestimate the real probability.

### 5.6 Alert thresholds

The model always returns the five highest scores, also for a patient without any of the diseases. To tell the clinician when none of them is worth acting on, each hypothesis is compared with an alert threshold: the F2-optimal validation threshold of its disease. The thresholds are chosen on the out-of-fold training scores, never on the test set.

F2 weighs recall four times as much as precision. EVIDEA is a screening aid for rare diseases: a missed disease costs a delayed diagnosis, a false alert costs a second look by the clinician. The F1-optimal thresholds of section 5.1 are kept for the reported metrics, but as alert thresholds they missed clear cases: for simulated patients with a typical lab picture, the model ranked the right disease first, yet only 3% of Waldenström macroglobulinemia patients, 7% of acute promyelocytic leukemia patients and 20% of Budd-Chiari syndrome patients reached the F1 threshold. With F2 thresholds every one of the 16 diseases is flagged for at least 95% of them.

A threshold is used only when the disease model separates patients reasonably well, with a validation ROC AUC of at least 0.75. This holds for 16 of the 23 diseases. The other 7 (Behçet disease, Takayasu arteritis, eosinophilic granulomatosis with polyangiitis, MALT lymphoma, granulomatosis with polyangiitis, systemic-onset juvenile idiopathic arthritis and herpes simplex virus encephalitis) have a validation ROC AUC between 0.47 and 0.72. Their optimal threshold lies at about the prevalence (0.002 for Takayasu arteritis) and has a precision below 1%, so it would raise an alert for almost every patient. They still appear in the ranking, marked as a weak signal, but never raise an alert.

As a check, the model scored 100 simulated patients whose lab values were all drawn from the reference ranges (the "healthy" outcome of the simulated lab). One of them reached an alert threshold. Had the 7 weak diseases kept their thresholds, Takayasu arteritis would have been flagged for at least half of them.

The simulated lab also has one hand-made lab profile per disease, written from the clinical picture of the disease and not from MIMIC-IV records (section 5.7). For the 6 weak diseases other than Behçet disease, the right disease is among the five hypotheses for 80 to 100% of these patients. Behçet disease never is: its lab picture is mild, nonspecific inflammation, and the model has nothing to separate it by.

The thresholds are stored with the model version (`model_versions.eval_metrics`), so a new model brings its own. The API returns `alertThreshold` and `aboveThreshold` with every hypothesis; when no hypothesis reaches its threshold, the report says "No disease reached the alert threshold." The API also returns `weakSignal`, and the report lists weak-signal diseases in a separate group.

### 5.7 Simulated lab profiles

For the live demo the simulated lab returns one of 24 outcomes for each order: healthy (30%) or one of the 23 modelled diseases (equal shares of the remaining 70%; giant cell arteritis only for patients aged 50 or older). Each disease outcome changes the analytes that the disease typically changes, within ranges taken from its clinical description; every other analyte stays in the reference range. The chosen outcome is stored with the order and is never shown in the app, so the report is not biased by it.

A unit test scores 40 simulated patients per outcome with the trained model. It requires that each of the 16 diseases with an alert threshold is ranked first and flagged for at least 90% of its patients, that each weak disease except Behçet disease is in the top five for at least 80%, and that at most 5% of healthy patients raise an alert.

## 6. Explainability

Every hypothesis gets an explanation computed with exact TreeSHAP (`shap.TreeExplainer`): how much each lab test, age and sex raised or lowered the score of that disease for that patient. The four features of a test are summed into one contribution. Because Platt calibration is linear in log-odds, the SHAP values are scaled by its slope, so the base value plus all contributions equals the log-odds of the shown score exactly. Tests that were not measured also change the score; their total is shown separately. The case review page shows the contributions with each hypothesis, and the summary names the three values that raise the score most.

TreeSHAP was chosen over LIME because it is exact for tree models and gives the same answer every time; LIME fits a random local approximation that changes between runs. Contributions describe the model, not the disease.

## 7. Bias, limitations and ethical use

- **One hospital, one country.** MIMIC-IV comes from a single academic hospital in Boston. Lab equipment, reference ranges, patient mix and coding habits differ elsewhere. The model has not been validated outside MIMIC-IV.
- **Inpatients and emergency patients only, adults only.** Outpatients, where rare diseases are usually first suspected, and children are not represented.
- **Label noise.** Labels come from billing codes and discharge notes, not confirmed diagnoses. Some cases are wrong; some patients with a disease are hidden among the controls.
- **Inflated prevalence.** 28% of rows have a modelled disease, far more than in any real clinic. Scores are calibrated for this population and overestimate the risk elsewhere.
- **Subgroups.** Sex and age distributions of cases and controls are close (48% men in both; median age 67 vs 63), so sex and age alone do not separate cases from controls. Performance by sex, age group and ethnicity has not been measured. Some diseases have very different sex ratios (for example primary biliary cholangitis mostly affects women), so the model may use sex as evidence; SHAP shows when it does.
- **Coverage.** Only 23 of 150 selected diseases have enough patients for a model. A patient with any other disease still gets hypotheses from the 23, and the clinician must know that the list is not exhaustive.
- **Use.** EVIDEA is decision support for clinicians. A hypothesis is a reason to look, not a diagnosis; a missing hypothesis is not a reason to stop looking. A disclaimer ("Feature associations, not causal proof.") is stored with every explanation. No patient data leaves the EVIDEA database; MIMIC-IV data never enters it.

## 8. Using the model

### 8.1 Reproducing the training

```bash
cd ml
python -m venv .venv && .venv/Scripts/activate
pip install -e ".[report,dev]"
python scripts/train_model.py         # about 30 minutes on a laptop CPU
python scripts/learning_curve.py      # about 10 minutes
python scripts/ablation.py            # about 25 minutes
python scripts/evaluate_model.py      # figures in docs/figures/
python scripts/export_model.py        # artifacts/evidea_model.joblib, register_model.sql
```

The earlier pipeline steps (disease selection, labelling, lab extraction, features) need the raw Orphadata and MIMIC-IV files and are described in the [ML README](../ml/README.md). All randomness is seeded (`--seed 42`); the export refuses to run if a feature has no lab mapping, and the worker refuses to load a model trained with another scikit-learn version.

### 8.2 Running predictions

The model runs inside EVIDEA:

1. Start the stack with `docker compose up` and register the model as described in the [root README](../README.md) (`WORKER_MODEL_PATH=/models/evidea_model.joblib`).
2. In the web app, open a patient, create a clinical case with lab results, and press **Submit for Analysis**. The API call is `POST /api/v1/cases/{caseId}/prediction-runs` ([API docs](api/README.md)).
3. The worker picks up the run, scores the lab results of the last 7 days of the case and stores up to five hypotheses with scores and SHAP explanations. The case page shows them when the run is completed; `GET /api/v1/prediction-runs/{runId}` returns them over the API.

A case without any of the 46 modelled lab tests in the window is marked **unsupported** instead of being scored.

### 8.3 Logging and errors

The worker writes structured JSON logs (`structlog`). For every run it logs `prediction_started`, then `prediction_scored` with the model name and version, latency, number of input lab values, number of candidate diseases and the ranked hypotheses (Orphanet code and score). Lab values, names and other patient data are not logged; the full input snapshot and the results are stored in the database with the run.

| Situation | Behaviour |
|---|---|
| Model file missing or unreadable | worker logs `model_load_failed` with the path and exits with code 1 |
| Model trained with another scikit-learn version | worker refuses to start with a clear error |
| No usable lab values in the case | run marked `unsupported`, `prediction_unsupported` logged |
| Exception inside the model | run marked `failed` with a generic message, stack trace logged as `prediction_failed` |
| Run stuck in processing for 10 minutes | run marked `failed`, `prediction_timed_out` logged |

### 8.4 Tests

`ml/tests` covers the training, evaluation, ablation, dataset and source parsing code with synthetic data (99% line coverage of `evidea_ml`); `backend/app/tests` covers the inference code, SHAP explanations, worker logging and the prediction API (80% coverage gate). Both run in GitHub Actions on every push.

## 9. Future work

- **Hyperparameter search and model comparison.** Tune the shared hyperparameters with randomized search on the cross-validation folds and compare with regularised logistic regression and random forests.
- **More patients per disease.** The learning curve is flat for more rows of the same mix, so the gain must come from more patients *with* rare diseases: MIMIC-III or eICU, or broader ICD mappings with manual review, would also give more of the 127 diseases a model.
- **Class weights.** Retrain without balanced class weights, which the ablation found slightly better, and re-check calibration and thresholds.
- **External validation** on another hospital's data before any clinical use.
- **Subgroup analysis** by sex, age group and ethnicity on the test set.
- **Longitudinal features.** Trends over several admissions instead of one admission.
- **Symptoms and anamnesis.** EVIDEA collects them, but the model does not use them yet.
