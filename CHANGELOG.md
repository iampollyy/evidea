# Changelog

Notable project changes are recorded here. This changelog follows the
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) format. The API URL version, OpenAPI
contract version, and database migration sequence are tracked separately.

## [Unreleased]

### Added

- CI/CD: Docker images published to GHCR with commit-SHA tags, automatic deployment to a
  self-hosted runner with health checks and rollback, test and coverage summaries on run pages,
  SonarCloud quality gate, CODEOWNERS, pull request template and the
  [CI/CD documentation](docs/ci-cd.md).
- Supply-chain hardening: GitHub Actions pinned to commit SHAs (Node.js 24 versions) and Python
  images installed from hash-locked `requirements.lock` files using binary wheels only.
- Getting-started and end-to-end API integration guides.
- System architecture and prediction-workflow diagrams.
- API error, pagination, and versioning guides.
- Schemathesis contract checks in CI and direct parity checks for deterministic health examples.
- API documentation index (`docs/api/README.md`) and backend README (`backend/app/README.md`).
- Test that keeps implemented routes and the OpenAPI contract in sync.
- Frontend: new-case wizard (vital signs → anamnesis → lab data), anamnesis, laboratory and
  diagnostic tabs in the patient profile, submit for analysis, run progress, results and a
  run-error screen with retry.
- Frontend: Playwright end-to-end test from the patient card to the diagnostic report, run on
  desktop and at 412 px in CI.
- Lab orders: "Order Lab Tests" on the patient's Laboratory Tests tab orders every lab panel.
  The worker simulates the laboratory: it accepts the order, then returns one report per panel
  (with earlier archive draws for a patient without labs). Migration 0015, Lab orders API,
  pending rows and an order status line in the UI.
- Alert thresholds: `export_model.py` stores a per-disease threshold (F2-optimal on out-of-fold
  validation scores, `--alert-beta`, only for diseases with validation ROC AUC ≥ 0.75) in
  `model_versions.eval_metrics` and lists the other diseases as `weak_signal`. Every hypothesis
  returns `alertThreshold`, `aboveThreshold` and `weakSignal`; the report marks each hypothesis,
  lists weak-signal diseases under "Weak signal" and says "No disease reached the alert
  threshold." when none does. Re-running `register-model` updates the metrics of an already
  registered model.
- Simulated lab profiles: each lab order returns a healthy patient (30%) or the typical lab
  picture of one of the 23 modelled diseases, following the patient's sex (giant cell arteritis
  only from age 50). A model test checks that every disease with an alert threshold ranks first
  and raises an alert for its simulated patients.
- ML: MIMIC-IV-ED triage study. `scripts/ed_coverage.py` reports how many admissions have an ED
  stay and triage vital signs (41% of admissions, 43% of cases, 40% of controls).
  `scripts/triage_ablation.py` compares age/sex, age/sex + "has triage", labs, and labs + six
  triage vital signs on out-of-fold scores with a paired bootstrap ΔAUC. Adding vital signs
  changes macro ROC AUC by +0.001 (95% CI −0.004…+0.007), so the deployed model stays on labs,
  age and sex. `disease_auc` and `paired_auc_delta` added to `evidea_ml.evaluation`.

### Changed

- CI passwords moved from workflow files to GitHub Secrets; workflows can be started manually.
- Backend and migration images use multi-stage builds: the final images contain only the
  virtual environment and runtime files, without pip or source code.
- Docker Compose image names take `IMAGE_PREFIX` and `IMAGE_TAG`, so the same file runs local
  builds and registry images.
- Frontend: API errors are handled in one place. An expired session opens a "Sign in again"
  dialog that returns to the page, validation errors are shown next to their fields, and a failed
  explanation load is told apart from a method that was not computed.
- Frontend: reports from the demo stub model show a demo-mode banner and are no longer labelled
  as Transformer or Gradient Boosting output. The stub adds `demo: true` to explanation data.
- Frontend: patient profile tabs wrap on narrow screens instead of scrolling.
- Frontend: the Clinical History profile tab is removed; case statuses are now Analyzed,
  In progress, Failed and Not analyzed; overview vital signs are read-only.
- `GET /patients/{patientId}/lab-reports`: the patient's full lab history, newest first.
- `labReportCount`, `latestRunStatus` and `updatedAt` in case summaries.
- `seeds/demo_lab_history.sql`: demo lab history that stands in for the laboratory system.
- A new case links every lab report the patient already has; the prediction snapshot keeps each
  lab value with its collection date (snapshot schema version 2).
- Swagger UI (`/api/v1/docs`) now shows the committed OpenAPI contract with descriptions, examples
  and error responses instead of the bare schema generated from code.

### Fixed

- Frontend: after one user signs out, the next user to sign in, whatever their role, opens their
  own home page instead of the previous user's page, which showed "Access denied" when the roles
  differed. A page saved for after sign-in opens only if it belongs to the signed-in role.
- Frontend: the "Access denied" page uses the sign-in page layout and has a "Go to Home" button.
