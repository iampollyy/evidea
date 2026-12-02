BEGIN;

INSERT INTO lab_categories (code, name) VALUES
    ('HEM', 'Hematology'),
    ('BIO', 'Biochemistry'),
    ('URI', 'Urinalysis')
ON CONFLICT (code) DO NOTHING;

INSERT INTO lab_panels (category_id, code, name)
SELECT c.category_id, p.code, p.name
FROM (VALUES
    ('HEM', 'CBC', 'Complete blood count'),
    ('HEM', 'DIFF', 'White blood cell differential'),
    ('HEM', 'COAG', 'Coagulation'),
    ('BIO', 'CHEM', 'Blood chemistry'),
    ('BIO', 'LFT', 'Liver function tests'),
    ('BIO', 'MUSCLE', 'Muscle enzymes'),
    ('URI', 'UA', 'Urinalysis')
) AS p (category, code, name)
JOIN lab_categories c ON c.code = p.category
ON CONFLICT (code) DO NOTHING;

INSERT INTO lab_analytes (panel_id, code, name, unit, data_type)
SELECT lp.panel_id, a.code, a.name, a.unit, 'numeric'
FROM (VALUES
    ('CBC', 'HGB', 'Hemoglobin', 'g/dL'),
    ('CBC', 'HCT', 'Hematocrit', '%'),
    ('CBC', 'RBC', 'Red blood cells', '10^12/L'),
    ('CBC', 'WBC', 'White blood cells', '10^9/L'),
    ('CBC', 'PLT', 'Platelets', '10^9/L'),
    ('CBC', 'MCV', 'Mean corpuscular volume', 'fL'),
    ('CBC', 'MCH', 'Mean corpuscular hemoglobin', 'pg'),
    ('CBC', 'MCHC', 'Mean corpuscular hemoglobin concentration', 'g/dL'),
    ('CBC', 'RDW', 'Red cell distribution width', '%'),
    ('CBC', 'RDW_SD', 'Red cell distribution width (SD)', 'fL'),
    ('DIFF', 'NEUT_PCT', 'Neutrophils', '%'),
    ('DIFF', 'LYMPH_PCT', 'Lymphocytes', '%'),
    ('DIFF', 'MONO_PCT', 'Monocytes', '%'),
    ('DIFF', 'EOS_PCT', 'Eosinophils', '%'),
    ('DIFF', 'BASO_PCT', 'Basophils', '%'),
    ('DIFF', 'IG_PCT', 'Immature granulocytes', '%'),
    ('DIFF', 'NEUT_ABS', 'Neutrophils absolute', '10^9/L'),
    ('DIFF', 'LYMPH_ABS', 'Lymphocytes absolute', '10^9/L'),
    ('DIFF', 'MONO_ABS', 'Monocytes absolute', '10^9/L'),
    ('DIFF', 'EOS_ABS', 'Eosinophils absolute', '10^9/L'),
    ('DIFF', 'BASO_ABS', 'Basophils absolute', '10^9/L'),
    ('COAG', 'PT', 'Prothrombin time', 's'),
    ('COAG', 'INR', 'International normalized ratio', NULL),
    ('COAG', 'APTT', 'Activated partial thromboplastin time', 's'),
    ('CHEM', 'NA', 'Sodium', 'mmol/L'),
    ('CHEM', 'K', 'Potassium', 'mmol/L'),
    ('CHEM', 'CL', 'Chloride', 'mmol/L'),
    ('CHEM', 'HCO3', 'Bicarbonate', 'mmol/L'),
    ('CHEM', 'AGAP', 'Anion gap', 'mmol/L'),
    ('CHEM', 'BUN', 'Urea nitrogen', 'mg/dL'),
    ('CHEM', 'CREA', 'Creatinine', 'mg/dL'),
    ('CHEM', 'GLU', 'Glucose', 'mg/dL'),
    ('CHEM', 'CA', 'Calcium total', 'mg/dL'),
    ('CHEM', 'MG', 'Magnesium', 'mg/dL'),
    ('CHEM', 'PHOS', 'Phosphate', 'mg/dL'),
    ('CHEM', 'LACT', 'Lactate', 'mmol/L'),
    ('MUSCLE', 'ALT', 'Alanine aminotransferase', 'U/L'),
    ('MUSCLE', 'AST', 'Aspartate aminotransferase', 'U/L'),
    ('LFT', 'ALP', 'Alkaline phosphatase', 'U/L'),
    ('LFT', 'TBIL', 'Bilirubin total', 'mg/dL'),
    ('LFT', 'ALB', 'Albumin', 'g/dL'),
    ('UA', 'U_PH', 'Urine pH', NULL),
    ('UA', 'U_SG', 'Urine specific gravity', NULL),
    ('UA', 'U_RBC', 'Urine red blood cells', '/hpf'),
    ('UA', 'U_WBC', 'Urine white blood cells', '/hpf'),
    ('UA', 'U_EPI', 'Urine epithelial cells', '/hpf')
) AS a (panel, code, name, unit)
JOIN lab_panels lp ON lp.code = a.panel
ON CONFLICT (code) DO NOTHING;

COMMIT;
