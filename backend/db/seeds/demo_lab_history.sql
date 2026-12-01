BEGIN;

CREATE TEMP TABLE demo_lab_values (code, base, per_step, per_step_k, per_k, digits) ON COMMIT DROP AS
VALUES ('HGB', 14.4, 0, -0.4, 0, 1),
       ('HCT', 43.2, 0, -1.2, 0, 1),
       ('RBC', 4.8, 0, -0.13, 0, 2),
       ('WBC', 5.8, 0, 0, 2.2, 1),
       ('PLT', 230, 0, 0, 70, 0),
       ('MCV', 88, 0, 0, 6, 0),
       ('MCH', 29.5, 0, 0, 2, 1),
       ('MCHC', 33.5, 0, 0, 1, 1),
       ('RDW', 13.0, 0, 0, 1.5, 1),
       ('RDW_SD', 42, 0, 0, 4, 1),
       ('NEUT_PCT', 58, 0, 0, 10, 1),
       ('LYMPH_PCT', 30, 0, 0, -8, 1),
       ('MONO_PCT', 7, 0, 0, 2, 1),
       ('EOS_PCT', 2.5, 0, 0, -1, 1),
       ('BASO_PCT', 0.5, 0, 0, 0.3, 1),
       ('IG_PCT', 0.3, 0, 0, 0.2, 1),
       ('NEUT_ABS', 3.36, 0, 0, 2.08, 2),
       ('LYMPH_ABS', 1.75, 0, 0, 0, 2),
       ('MONO_ABS', 0.41, 0, 0, 0.31, 2),
       ('EOS_ABS', 0.145, 0, 0, -0.025, 2),
       ('BASO_ABS', 0.03, 0, 0, 0.035, 2),
       ('PT', 12.0, 0, 0, 1.2, 1),
       ('INR', 1.0, 0, 0, 0.1, 1),
       ('APTT', 30, 0, 0, 5, 1),
       ('NA', 140, 0, 0, -3, 0),
       ('K', 4.2, 0, 0, 0.4, 1),
       ('CL', 103, 0, 0, -3, 0),
       ('HCO3', 25, 0, 0, 2, 0),
       ('AGAP', 12, 0, 0, -2, 0),
       ('BUN', 15, 0, 0, 6, 0),
       ('CREA', 0.9, 0, 0, 0.3, 1),
       ('GLU', 95, 0, 0, 25, 0),
       ('CA', 9.4, 0, 0, -0.5, 1),
       ('MG', 2.0, 0, 0, 0.2, 1),
       ('PHOS', 3.5, 0, 0, 0.6, 1),
       ('LACT', 1.2, 0, 0, 0.6, 1),
       ('ALP', 75, 0, 0, 30, 0),
       ('TBIL', 0.6, 0, 0, 0.4, 1),
       ('ALB', 4.2, 0, 0, -0.4, 1),
       ('CK', 250, 250, 500, 0, 0),
       ('ALT', 28, 8, 20, 0, 0),
       ('AST', 26, 10, 22, 0, 0),
       ('LDH', 210, 30, 70, 0, 0),
       ('MYO_U', NULL, NULL, NULL, NULL, NULL),
       ('U_PH', 6.0, 0, 0, 1.0, 1),
       ('U_SG', 1.015, 0, 0, 0.010, 3),
       ('U_RBC', 1, 0, 0, 2, 0),
       ('U_WBC', 2, 0, 0, 3, 0),
       ('U_EPI', 0, 0, 0, 2, 0);

CREATE TEMP TABLE planned_lab_reports ON COMMIT DROP AS
SELECT gen_random_uuid() AS report_id,
       t.patient_id,
       t.k,
       v.step,
       lp.panel_id,
       date_trunc('hour', now()) - make_interval(days => v.days_ago) AS collected
FROM (
    SELECT p.patient_id, (abs(hashtext(p.patient_id::text)) % 100) / 100.0 AS k
    FROM patients p
    WHERE p.deleted_at IS NULL
) AS t
CROSS JOIN (VALUES (1, 180), (2, 60), (3, 7)) AS v (step, days_ago)
JOIN lab_panels lp ON lp.is_active
WHERE EXISTS (
          SELECT 1
          FROM lab_analytes a
          JOIN demo_lab_values d ON d.code = a.code
          WHERE a.panel_id = lp.panel_id AND a.is_active
      )
  AND NOT EXISTS (
          SELECT 1
          FROM lab_reports r
          WHERE r.patient_id = t.patient_id AND r.panel_id = lp.panel_id
      );

INSERT INTO lab_reports (report_id, patient_id, panel_id, collected)
SELECT report_id, patient_id, panel_id, collected
FROM planned_lab_reports;

INSERT INTO lab_results_items (report_id, analyte_id, numeric_val, text_val)
SELECT pl.report_id,
       a.analyte_id,
       CASE WHEN a.data_type = 'numeric'
            THEN round(d.base + d.per_step * pl.step + d.per_step_k * pl.step * pl.k + d.per_k * pl.k,
                       d.digits)
       END,
       CASE WHEN a.code = 'MYO_U'
            THEN CASE WHEN pl.step = 3 AND pl.k >= 0.5 THEN 'true' ELSE 'false' END
       END
FROM planned_lab_reports pl
JOIN lab_analytes a ON a.panel_id = pl.panel_id AND a.is_active
JOIN demo_lab_values d ON d.code = a.code;

COMMIT;
