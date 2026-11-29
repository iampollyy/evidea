BEGIN;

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
      AND NOT EXISTS (SELECT 1 FROM lab_reports r WHERE r.patient_id = p.patient_id)
) AS t
CROSS JOIN (VALUES (1, 180), (2, 60), (3, 7)) AS v (step, days_ago)
JOIN lab_panels lp ON lp.code IN ('MUSCLE', 'CBC') AND lp.is_active;

INSERT INTO lab_reports (report_id, patient_id, panel_id, collected)
SELECT report_id, patient_id, panel_id, collected
FROM planned_lab_reports;

INSERT INTO lab_results_items (report_id, analyte_id, numeric_val, text_val)
SELECT pl.report_id,
       a.analyte_id,
       CASE a.code
           WHEN 'CK' THEN round(250 + pl.step * (250 + 500 * pl.k))
           WHEN 'ALT' THEN round(28 + pl.step * (8 + 20 * pl.k))
           WHEN 'AST' THEN round(26 + pl.step * (10 + 22 * pl.k))
           WHEN 'LDH' THEN round(210 + pl.step * (30 + 70 * pl.k))
           WHEN 'HGB' THEN round(14.4 - pl.step * 0.4 * pl.k, 1)
           WHEN 'WBC' THEN round(5.8 + 2.2 * pl.k, 1)
           WHEN 'PLT' THEN round(230 + 70 * pl.k)
       END,
       CASE a.code
           WHEN 'MYO_U' THEN CASE WHEN pl.step = 3 AND pl.k >= 0.5 THEN 'true' ELSE 'false' END
       END
FROM planned_lab_reports pl
JOIN lab_analytes a ON a.panel_id = pl.panel_id AND a.is_active
WHERE a.code IN ('CK', 'ALT', 'AST', 'LDH', 'MYO_U', 'HGB', 'WBC', 'PLT');

COMMIT;
