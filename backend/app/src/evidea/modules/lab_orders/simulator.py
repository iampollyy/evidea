from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import timedelta
from random import Random
from typing import Literal

LabDraw = dict[str, float | bool]
ScenarioGroup = Literal["healthy", "strong", "weak"]

ARCHIVE_DRAWS = (timedelta(days=180), timedelta(days=60))
SAMPLE_MARGIN = 0.15


@dataclass(frozen=True)
class Range:
    low: float
    high: float
    digits: int


@dataclass(frozen=True)
class Scenario:
    code: str
    name: str
    group: ScenarioGroup
    orpha_code: str | None = None
    min_age: int | None = None
    overrides: Mapping[str, Range] = field(default_factory=dict)
    flags: Mapping[str, bool] = field(default_factory=dict)


HEALTHY_RANGES: dict[str, Range] = {
    "HGB": Range(12.5, 16.5, 1),
    "MCH": Range(27.5, 32.0, 1),
    "MCHC": Range(32.6, 34.6, 1),
    "RBC": Range(4.0, 5.9, 2),
    "HCT": Range(36.0, 50.0, 1),
    "MCV": Range(80.0, 100.0, 0),
    "WBC": Range(4.5, 10.0, 1),
    "PLT": Range(160.0, 380.0, 0),
    "RDW": Range(11.8, 14.5, 1),
    "RDW_SD": Range(39.0, 46.0, 1),
    "NEUT_PCT": Range(45.0, 70.0, 1),
    "LYMPH_PCT": Range(22.0, 40.0, 1),
    "MONO_PCT": Range(3.0, 10.0, 1),
    "EOS_PCT": Range(1.0, 5.0, 1),
    "BASO_PCT": Range(0.2, 1.0, 1),
    "IG_PCT": Range(0.0, 0.5, 1),
    "NEUT_ABS": Range(2.0, 6.5, 2),
    "LYMPH_ABS": Range(1.0, 4.0, 2),
    "MONO_ABS": Range(0.2, 1.0, 2),
    "EOS_ABS": Range(0.0, 0.5, 2),
    "BASO_ABS": Range(0.0, 0.1, 2),
    "PT": Range(11.0, 13.5, 1),
    "INR": Range(0.9, 1.1, 2),
    "APTT": Range(26.0, 35.0, 1),
    "NA": Range(136.0, 144.0, 0),
    "K": Range(3.6, 4.9, 1),
    "CL": Range(99.0, 107.0, 0),
    "HCO3": Range(23.0, 29.0, 0),
    "AGAP": Range(8.0, 15.0, 0),
    "BUN": Range(8.0, 20.0, 0),
    "CREA": Range(0.6, 1.1, 2),
    "GLU": Range(75.0, 105.0, 0),
    "CA": Range(8.7, 10.1, 1),
    "MG": Range(1.8, 2.4, 1),
    "PHOS": Range(2.7, 4.4, 1),
    "LACT": Range(0.6, 1.6, 1),
    "ALT": Range(10.0, 35.0, 0),
    "AST": Range(12.0, 33.0, 0),
    "ALP": Range(45.0, 110.0, 0),
    "TBIL": Range(0.3, 1.0, 1),
    "ALB": Range(3.8, 4.9, 1),
    "CK": Range(50.0, 200.0, 0),
    "LDH": Range(140.0, 240.0, 0),
    "U_PH": Range(5.5, 7.0, 1),
    "U_SG": Range(1.010, 1.025, 3),
    "U_RBC": Range(0.0, 2.0, 0),
    "U_WBC": Range(0.0, 4.0, 0),
    "U_EPI": Range(0.0, 3.0, 0),
}

SEX_RANGES: dict[str, dict[str, Range]] = {
    "female": {"HGB": Range(12.0, 15.2, 1)},
    "male": {"HGB": Range(13.5, 16.8, 1)},
}

HEALTHY_FLAGS: dict[str, bool] = {"MYO_U": False}

DIFFERENTIAL = {
    "NEUT_PCT": "NEUT_ABS",
    "LYMPH_PCT": "LYMPH_ABS",
    "MONO_PCT": "MONO_ABS",
    "EOS_PCT": "EOS_ABS",
    "BASO_PCT": "BASO_ABS",
    "IG_PCT": None,
}
REMAINDER = "NEUT_PCT"
NORMAL_PT_SECONDS = 12.3

HEALTHY = Scenario(code="healthy", name="Healthy", group="healthy")
HEALTHY_WEIGHT = 0.3

R = Range

DISEASES: tuple[Scenario, ...] = (
    Scenario(
        code="budd-chiari-syndrome",
        name="Budd-Chiari syndrome",
        group="strong",
        orpha_code="ORPHA:131",
        overrides={
            "HGB": R(9.5, 10.5, 1),
            "WBC": R(11.4, 12.6, 1),
            "PLT": R(233, 257, 0),
            "PT": R(14.5, 16.0, 1),
            "NA": R(126, 139, 0),
            "CREA": R(1.43, 1.57, 2),
            "GLU": R(75, 83, 0),
            "ALT": R(38, 42, 0),
            "AST": R(38, 42, 0),
            "ALP": R(228, 252, 0),
            "TBIL": R(2.1, 2.4, 1),
            "ALB": R(3.2, 3.5, 1),
        },
    ),
    Scenario(
        code="primary-biliary-cholangitis",
        name="Primary biliary cholangitis",
        group="strong",
        orpha_code="ORPHA:186",
        overrides={
            "HGB": R(13.8, 15.2, 1),
            "MCH": R(28.3, 31.2, 1),
            "WBC": R(3.8, 4.2, 1),
            "PLT": R(196, 217, 0),
            "RDW": R(12.5, 13.8, 1),
            "INR": R(0.92, 1.02, 2),
            "NA": R(133, 147, 0),
            "CREA": R(0.81, 0.89, 2),
            "GLU": R(86, 94, 0),
            "ALT": R(28, 32, 0),
            "AST": R(69, 76, 0),
            "ALP": R(522, 578, 0),
            "TBIL": R(1.3, 1.5, 1),
            "ALB": R(2.9, 3.1, 1),
        },
    ),
    Scenario(
        code="multiple-myeloma",
        name="Multiple myeloma",
        group="strong",
        orpha_code="ORPHA:29073",
        overrides={
            "HGB": R(8.7, 9.7, 1),
            "MCH": R(28.3, 31.2, 1),
            "WBC": R(2.9, 3.1, 1),
            "PLT": R(142, 158, 0),
            "RDW": R(15.4, 17.1, 1),
            "LYMPH_PCT": R(42.8, 47.2, 1),
            "NA": R(124, 136, 0),
            "K": R(4.0, 4.5, 1),
            "HCO3": R(25, 27, 0),
            "AGAP": R(4, 6, 0),
            "BUN": R(30, 33, 0),
            "CREA": R(2.23, 2.47, 2),
            "CA": R(11.2, 12.3, 1),
            "PHOS": R(5.0, 5.6, 1),
            "ALT": R(21, 24, 0),
            "TBIL": R(0.6, 0.8, 1),
            "ALB": R(3.0, 3.3, 1),
        },
    ),
    Scenario(
        code="sweet-syndrome",
        name="Sweet syndrome",
        group="strong",
        orpha_code="ORPHA:3243",
        overrides={
            "HGB": R(12.3, 13.7, 1),
            "MCH": R(30.9, 34.1, 1),
            "WBC": R(18.4, 20.3, 1),
            "PLT": R(238, 262, 0),
            "RDW": R(11.4, 12.6, 1),
            "NEUT_PCT": R(73.3, 81.0, 1),
            "LYMPH_PCT": R(13.3, 14.7, 1),
            "MONO_PCT": R(4.2, 4.6, 1),
            "EOS_PCT": R(0.2, 0.4, 1),
            "BASO_PCT": R(0.5, 0.7, 1),
            "IG_PCT": R(4.8, 5.2, 1),
            "NA": R(128, 142, 0),
            "K": R(4.0, 4.5, 1),
            "BUN": R(13, 15, 0),
            "CREA": R(0.57, 0.63, 2),
            "GLU": R(76, 84, 0),
            "CA": R(7.9, 8.7, 1),
            "ALT": R(21, 24, 0),
            "AST": R(19, 21, 0),
            "ALP": R(90, 100, 0),
            "TBIL": R(0.1, 0.3, 1),
            "ALB": R(2.9, 3.3, 1),
        },
    ),
    Scenario(
        code="essential-thrombocythemia",
        name="Essential thrombocythemia",
        group="strong",
        orpha_code="ORPHA:3318",
        overrides={
            "WBC": R(8.5, 12.0, 1),
            "PLT": R(720, 1250, 0),
        },
    ),
    Scenario(
        code="waldenstrom-macroglobulinemia",
        name="Waldenström macroglobulinemia",
        group="strong",
        orpha_code="ORPHA:33226",
        overrides={
            "HGB": R(9.3, 10.3, 1),
            "MCH": R(24.7, 27.3, 1),
            "WBC": R(11.4, 12.6, 1),
            "PLT": R(133, 147, 0),
            "RDW": R(12.9, 14.3, 1),
            "LYMPH_PCT": R(57.0, 63.0, 1),
            "MONO_PCT": R(6.2, 6.8, 1),
            "EOS_PCT": R(0.0, 0.1, 1),
            "PT": R(12.7, 14.0, 1),
            "APTT": R(38.0, 42.0, 1),
            "NA": R(135, 149, 0),
            "K": R(3.5, 3.9, 1),
            "HCO3": R(28, 32, 0),
            "AGAP": R(6, 8, 0),
            "BUN": R(9, 11, 0),
            "CREA": R(0.66, 0.73, 2),
            "GLU": R(91, 101, 0),
            "CA": R(9.6, 10.6, 1),
            "MG": R(2.0, 2.2, 1),
            "PHOS": R(3.4, 3.7, 1),
            "ALT": R(9, 11, 0),
            "AST": R(21, 24, 0),
            "ALP": R(113, 125, 0),
            "TBIL": R(1.4, 1.6, 1),
            "ALB": R(3.8, 4.2, 1),
            "U_RBC": R(6, 8, 0),
        },
    ),
    Scenario(
        code="giant-cell-arteritis",
        name="Giant cell arteritis",
        group="strong",
        orpha_code="ORPHA:397",
        min_age=50,
        overrides={
            "HGB": R(12.3, 13.7, 1),
            "MCH": R(25.9, 28.6, 1),
            "WBC": R(10.4, 11.6, 1),
            "PLT": R(321, 354, 0),
            "RDW": R(12.2, 13.4, 1),
            "NEUT_PCT": R(73.6, 81.4, 1),
            "LYMPH_PCT": R(18.4, 20.3, 1),
            "MONO_PCT": R(3.9, 4.3, 1),
            "EOS_PCT": R(0.0, 0.1, 1),
            "BASO_PCT": R(0.5, 0.7, 1),
            "NA": R(135, 149, 0),
            "K": R(4.6, 5.0, 1),
            "HCO3": R(28, 32, 0),
            "BUN": R(13, 15, 0),
            "CREA": R(0.57, 0.63, 2),
            "GLU": R(171, 189, 0),
            "CA": R(9.2, 10.2, 1),
            "MG": R(2.0, 2.2, 1),
            "ALT": R(43, 47, 0),
            "AST": R(11, 13, 0),
            "ALP": R(80, 88, 0),
            "TBIL": R(0.1, 0.3, 1),
            "ALB": R(3.1, 3.4, 1),
        },
    ),
    Scenario(
        code="acute-monocytic-leukemia",
        name="Acute monoblastic/monocytic leukemia",
        group="strong",
        orpha_code="ORPHA:514",
        overrides={
            "HGB": R(6.2, 6.8, 1),
            "MCH": R(29.9, 33.1, 1),
            "WBC": R(22.0, 24.3, 1),
            "PLT": R(38, 42, 0),
            "RDW": R(17.3, 19.2, 1),
            "NEUT_PCT": R(1.9, 2.1, 1),
            "LYMPH_PCT": R(18.9, 20.9, 1),
            "MONO_PCT": R(45.1, 49.9, 1),
            "EOS_PCT": R(0.0, 0.1, 1),
            "BASO_PCT": R(0.6, 0.8, 1),
            "IG_PCT": R(5.7, 6.3, 1),
            "PT": R(14.6, 16.1, 1),
            "APTT": R(30.1, 33.3, 1),
            "NA": R(137, 151, 0),
            "K": R(3.1, 3.4, 1),
            "HCO3": R(27, 29, 0),
            "BUN": R(9, 11, 0),
            "CREA": R(1.75, 1.93, 2),
            "GLU": R(66, 74, 0),
            "CA": R(8.7, 9.6, 1),
            "PHOS": R(2.4, 2.6, 1),
            "LACT": R(3.8, 4.2, 1),
            "ALT": R(16, 18, 0),
            "AST": R(11, 13, 0),
            "ALP": R(38, 42, 0),
            "TBIL": R(0.2, 0.4, 1),
            "ALB": R(4.0, 4.4, 1),
            "U_RBC": R(24, 26, 0),
        },
    ),
    Scenario(
        code="acute-promyelocytic-leukemia",
        name="Acute promyelocytic leukemia",
        group="strong",
        orpha_code="ORPHA:520",
        overrides={
            "HGB": R(6.2, 6.8, 1),
            "MCH": R(31.4, 34.6, 1),
            "WBC": R(9.5, 10.5, 1),
            "PLT": R(51, 56, 0),
            "RDW": R(16.4, 18.1, 1),
            "NEUT_PCT": R(4.8, 5.2, 1),
            "LYMPH_PCT": R(59.4, 65.6, 1),
            "MONO_PCT": R(0.9, 1.1, 1),
            "EOS_PCT": R(0.0, 0.1, 1),
            "BASO_PCT": R(1.3, 1.5, 1),
            "IG_PCT": R(7.1, 7.9, 1),
            "PT": R(16.4, 18.1, 1),
            "APTT": R(22.8, 25.2, 1),
            "NA": R(137, 151, 0),
            "K": R(3.5, 3.9, 1),
            "HCO3": R(27, 29, 0),
            "BUN": R(7, 9, 0),
            "CREA": R(0.57, 0.63, 2),
            "GLU": R(190, 210, 0),
            "CA": R(9.0, 10.0, 1),
            "PHOS": R(4.0, 4.5, 1),
            "LACT": R(0.7, 0.9, 1),
            "ALT": R(50, 56, 0),
            "AST": R(58, 64, 0),
            "ALP": R(95, 105, 0),
            "TBIL": R(0.1, 0.3, 1),
            "ALB": R(4.0, 4.4, 1),
            "U_RBC": R(21, 24, 0),
        },
    ),
    Scenario(
        code="chronic-myeloid-leukemia",
        name="Chronic myeloid leukemia",
        group="strong",
        orpha_code="ORPHA:521",
        overrides={
            "HGB": R(9.8, 11.8, 1),
            "WBC": R(60.0, 190.0, 1),
            "PLT": R(420, 750, 0),
            "LYMPH_PCT": R(3.0, 8.0, 1),
            "MONO_PCT": R(1.5, 4.0, 1),
            "EOS_PCT": R(3.0, 7.0, 1),
            "BASO_PCT": R(3.0, 8.0, 1),
            "IG_PCT": R(10.0, 22.0, 1),
        },
    ),
    Scenario(
        code="microscopic-polyangiitis",
        name="Microscopic polyangiitis",
        group="strong",
        orpha_code="ORPHA:727",
        overrides={
            "HGB": R(9.3, 10.3, 1),
            "WBC": R(8.2, 9.0, 1),
            "PLT": R(309, 341, 0),
            "LYMPH_PCT": R(8.3, 9.2, 1),
            "NA": R(138, 152, 0),
            "K": R(5.0, 5.5, 1),
            "CL": R(93, 103, 0),
            "HCO3": R(18, 20, 0),
            "BUN": R(78, 87, 0),
            "CREA": R(3.61, 3.99, 2),
            "CA": R(8.3, 9.2, 1),
            "PHOS": R(4.2, 4.6, 1),
            "ALB": R(3.0, 3.3, 1),
            "U_RBC": R(55, 60, 0),
            "U_WBC": R(0, 2, 0),
        },
    ),
    Scenario(
        code="polycythemia-vera",
        name="Polycythemia vera",
        group="strong",
        orpha_code="ORPHA:729",
        overrides={
            "HGB": R(18.6, 21.0, 1),
            "MCH": R(23.5, 26.5, 1),
            "MCHC": R(31.0, 33.0, 1),
            "WBC": R(11.0, 15.0, 1),
            "PLT": R(460, 680, 0),
            "RDW": R(15.5, 18.0, 1),
        },
    ),
    Scenario(
        code="hereditary-spherocytosis",
        name="Hereditary spherocytosis",
        group="strong",
        orpha_code="ORPHA:822",
        overrides={
            "HGB": R(9.5, 10.5, 1),
            "MCH": R(29.8, 32.9, 1),
            "MCHC": R(35.8, 39.6, 1),
            "WBC": R(8.8, 9.7, 1),
            "PLT": R(321, 354, 0),
            "RDW": R(16.9, 18.6, 1),
            "GLU": R(133, 147, 0),
            "ALT": R(9, 11, 0),
            "TBIL": R(3.2, 3.5, 1),
        },
    ),
    Scenario(
        code="adult-onset-still-disease",
        name="Adult-onset Still disease",
        group="strong",
        orpha_code="ORPHA:829",
        overrides={
            "HGB": R(10.1, 11.1, 1),
            "MCH": R(28.3, 31.2, 1),
            "WBC": R(19.5, 21.5, 1),
            "PLT": R(196, 217, 0),
            "RDW": R(12.5, 13.8, 1),
            "NEUT_PCT": R(83.6, 92.4, 1),
            "LYMPH_PCT": R(6.2, 6.8, 1),
            "MONO_PCT": R(2.4, 2.6, 1),
            "EOS_PCT": R(2.9, 3.1, 1),
            "IG_PCT": R(4.8, 5.2, 1),
            "PT": R(11.6, 12.9, 1),
            "APTT": R(29.0, 32.0, 1),
            "NA": R(131, 145, 0),
            "K": R(4.0, 4.5, 1),
            "HCO3": R(25, 27, 0),
            "BUN": R(13, 15, 0),
            "CREA": R(0.81, 0.89, 2),
            "GLU": R(87, 97, 0),
            "CA": R(8.2, 9.1, 1),
            "MG": R(2.2, 2.4, 1),
            "PHOS": R(3.4, 3.7, 1),
            "ALT": R(107, 118, 0),
            "AST": R(95, 105, 0),
            "ALP": R(86, 96, 0),
            "TBIL": R(0.3, 0.5, 1),
            "ALB": R(3.0, 3.3, 1),
            "U_WBC": R(1, 3, 0),
        },
    ),
    Scenario(
        code="acute-liver-failure",
        name="Acute liver failure",
        group="strong",
        orpha_code="ORPHA:90062",
        overrides={
            "PLT": R(85, 135, 0),
            "PT": R(28.0, 42.0, 1),
            "HCO3": R(15, 19, 0),
            "CREA": R(1.30, 2.20, 2),
            "GLU": R(58, 74, 0),
            "LACT": R(3.0, 6.0, 1),
            "ALT": R(1600, 4200, 0),
            "AST": R(1500, 5200, 0),
            "TBIL": R(4.0, 10.0, 1),
            "ALB": R(2.7, 3.2, 1),
        },
    ),
    Scenario(
        code="neuroleptic-malignant-syndrome",
        name="Neuroleptic malignant syndrome",
        group="strong",
        orpha_code="ORPHA:94093",
        overrides={
            "HGB": R(11.6, 12.9, 1),
            "MCH": R(28.3, 31.2, 1),
            "WBC": R(9.5, 10.5, 1),
            "PLT": R(202, 223, 0),
            "RDW": R(13.0, 14.4, 1),
            "NEUT_PCT": R(66.5, 73.5, 1),
            "LYMPH_PCT": R(25.6, 28.2, 1),
            "MONO_PCT": R(6.2, 6.8, 1),
            "EOS_PCT": R(2.9, 3.1, 1),
            "PT": R(11.6, 12.9, 1),
            "APTT": R(22.8, 25.2, 1),
            "NA": R(147, 163, 0),
            "K": R(3.3, 3.7, 1),
            "CL": R(109, 121, 0),
            "HCO3": R(25, 27, 0),
            "AGAP": R(16, 18, 0),
            "BUN": R(14, 16, 0),
            "CREA": R(1.95, 2.15, 2),
            "GLU": R(87, 97, 0),
            "CA": R(9.0, 10.0, 1),
            "MG": R(2.1, 2.3, 1),
            "PHOS": R(2.4, 2.6, 1),
            "LACT": R(1.5, 1.7, 1),
            "ALT": R(100, 110, 0),
            "AST": R(271, 299, 0),
            "ALP": R(97, 108, 0),
            "TBIL": R(0.2, 0.4, 1),
            "ALB": R(4.0, 4.4, 1),
            "U_PH": R(5.9, 6.6, 1),
            "U_SG": R(1.025, 1.029, 3),
            "U_RBC": R(25, 28, 0),
            "U_WBC": R(1, 3, 0),
            "U_EPI": R(0, 2, 0),
        },
        flags={"MYO_U": True},
    ),
    Scenario(
        code="behcet-disease",
        name="Behçet disease",
        group="weak",
        orpha_code="ORPHA:117",
        overrides={
            "HGB": R(13.3, 14.7, 1),
            "MCH": R(27.6, 30.4, 1),
            "MCHC": R(31.0, 34.3, 1),
            "WBC": R(10.4, 11.6, 1),
            "PLT": R(142, 158, 0),
            "RDW": R(12.0, 13.3, 1),
            "RDW_SD": R(40.4, 44.6, 1),
            "NEUT_PCT": R(73.6, 81.4, 1),
            "LYMPH_PCT": R(22.2, 24.5, 1),
            "MONO_PCT": R(4.8, 5.4, 1),
            "EOS_PCT": R(1.4, 1.6, 1),
            "BASO_PCT": R(0.5, 0.7, 1),
            "PT": R(11.6, 12.9, 1),
            "APTT": R(29.0, 32.0, 1),
            "NA": R(129, 142, 0),
            "K": R(3.8, 4.2, 1),
            "CL": R(98, 108, 0),
            "HCO3": R(21, 24, 0),
            "AGAP": R(7, 9, 0),
            "BUN": R(7, 9, 0),
            "CREA": R(0.76, 0.84, 2),
            "GLU": R(86, 94, 0),
            "CA": R(8.4, 9.3, 1),
            "MG": R(2.0, 2.2, 1),
            "PHOS": R(3.0, 3.3, 1),
            "LACT": R(0.8, 1.0, 1),
            "ALT": R(28, 32, 0),
            "AST": R(44, 49, 0),
            "ALP": R(55, 61, 0),
            "TBIL": R(0.3, 0.5, 1),
            "ALB": R(4.0, 4.4, 1),
            "U_PH": R(5.9, 6.6, 1),
            "U_SG": R(1.016, 1.020, 3),
            "U_RBC": R(4, 6, 0),
            "U_WBC": R(0, 2, 0),
            "U_EPI": R(0, 2, 0),
        },
    ),
    Scenario(
        code="eosinophilic-granulomatosis-with-polyangiitis",
        name="Eosinophilic granulomatosis with polyangiitis",
        group="weak",
        orpha_code="ORPHA:183",
        overrides={
            "HGB": R(14.6, 16.2, 1),
            "WBC": R(12.8, 14.2, 1),
            "PLT": R(226, 249, 0),
            "RDW": R(12.5, 13.8, 1),
            "NEUT_PCT": R(54.6, 60.4, 1),
            "LYMPH_PCT": R(9.6, 10.6, 1),
            "MONO_PCT": R(6.2, 6.8, 1),
            "EOS_PCT": R(25.2, 27.8, 1),
            "BASO_PCT": R(0.5, 0.7, 1),
            "NA": R(133, 147, 0),
            "BUN": R(9, 11, 0),
            "CREA": R(0.88, 0.97, 2),
            "GLU": R(86, 94, 0),
            "ALT": R(21, 24, 0),
            "ALP": R(74, 81, 0),
            "ALB": R(4.0, 4.4, 1),
            "U_RBC": R(12, 14, 0),
        },
    ),
    Scenario(
        code="herpes-simplex-encephalitis",
        name="Herpes simplex virus encephalitis",
        group="weak",
        orpha_code="ORPHA:1930",
        overrides={
            "HGB": R(10.4, 11.6, 1),
            "MCH": R(28.8, 31.8, 1),
            "WBC": R(4.8, 5.2, 1),
            "PLT": R(124, 136, 0),
            "RDW": R(12.5, 13.8, 1),
            "LYMPH_PCT": R(14.2, 15.8, 1),
            "MONO_PCT": R(6.2, 6.8, 1),
            "EOS_PCT": R(0.0, 0.1, 1),
            "NA": R(124, 137, 0),
            "K": R(3.1, 3.5, 1),
            "CL": R(98, 108, 0),
            "HCO3": R(24, 26, 0),
            "BUN": R(5, 7, 0),
            "CREA": R(0.76, 0.84, 2),
            "GLU": R(119, 131, 0),
            "CA": R(8.6, 9.4, 1),
            "MG": R(2.0, 2.2, 1),
            "PHOS": R(2.4, 2.6, 1),
            "LACT": R(1.2, 1.4, 1),
            "ALT": R(39, 43, 0),
            "AST": R(24, 26, 0),
            "ALP": R(74, 81, 0),
            "TBIL": R(0.6, 0.8, 1),
            "ALB": R(4.1, 4.6, 1),
            "U_SG": R(1.018, 1.022, 3),
            "U_RBC": R(0, 2, 0),
            "U_WBC": R(1, 3, 0),
        },
    ),
    Scenario(
        code="takayasu-arteritis",
        name="Takayasu arteritis",
        group="weak",
        orpha_code="ORPHA:3287",
        overrides={
            "HGB": R(9.3, 10.3, 1),
            "MCH": R(27.2, 30.1, 1),
            "WBC": R(6.7, 7.3, 1),
            "PLT": R(226, 249, 0),
            "RDW": R(12.2, 13.4, 1),
            "NEUT_PCT": R(58.7, 64.9, 1),
            "LYMPH_PCT": R(28.1, 31.1, 1),
            "MONO_PCT": R(4.5, 5.0, 1),
            "EOS_PCT": R(2.9, 3.1, 1),
            "NA": R(129, 143, 0),
            "K": R(3.5, 3.9, 1),
            "HCO3": R(23, 26, 0),
            "BUN": R(11, 13, 0),
            "CREA": R(1.24, 1.36, 2),
            "GLU": R(66, 74, 0),
            "CA": R(9.4, 10.4, 1),
            "ALT": R(15, 17, 0),
            "AST": R(16, 18, 0),
            "ALP": R(78, 87, 0),
            "TBIL": R(1.0, 1.2, 1),
            "ALB": R(3.7, 4.1, 1),
            "U_RBC": R(0, 1, 0),
        },
    ),
    Scenario(
        code="malt-lymphoma",
        name="MALT lymphoma",
        group="weak",
        orpha_code="ORPHA:52417",
        overrides={
            "HGB": R(9.5, 10.5, 1),
            "MCH": R(24.2, 26.8, 1),
            "WBC": R(6.9, 7.6, 1),
            "PLT": R(292, 322, 0),
            "RDW": R(12.2, 13.4, 1),
            "LYMPH_PCT": R(38.5, 42.5, 1),
            "MONO_PCT": R(6.2, 6.8, 1),
            "EOS_PCT": R(0.9, 1.1, 1),
            "NA": R(133, 147, 0),
            "K": R(4.5, 4.9, 1),
            "HCO3": R(25, 27, 0),
            "BUN": R(13, 15, 0),
            "CREA": R(0.85, 0.95, 2),
            "GLU": R(116, 129, 0),
            "CA": R(9.3, 10.3, 1),
            "ALT": R(12, 14, 0),
            "AST": R(11, 13, 0),
            "ALP": R(78, 87, 0),
            "TBIL": R(0.3, 0.5, 1),
            "ALB": R(3.3, 3.6, 1),
            "U_RBC": R(0, 2, 0),
        },
    ),
    Scenario(
        code="systemic-onset-juvenile-idiopathic-arthritis",
        name="Systemic-onset juvenile idiopathic arthritis",
        group="weak",
        orpha_code="ORPHA:85414",
        overrides={
            "HGB": R(10.0, 11.1, 1),
            "MCH": R(28.3, 31.2, 1),
            "WBC": R(14.2, 15.8, 1),
            "PLT": R(665, 735, 0),
            "RDW": R(12.5, 13.8, 1),
            "NEUT_PCT": R(81.5, 90.1, 1),
            "LYMPH_PCT": R(12.1, 13.3, 1),
            "MONO_PCT": R(6.2, 6.8, 1),
            "EOS_PCT": R(0.9, 1.1, 1),
            "NA": R(135, 149, 0),
            "K": R(4.6, 5.0, 1),
            "HCO3": R(19, 21, 0),
            "BUN": R(12, 14, 0),
            "CREA": R(0.47, 0.53, 2),
            "GLU": R(66, 74, 0),
            "CA": R(8.7, 9.6, 1),
            "ALT": R(89, 98, 0),
            "AST": R(24, 26, 0),
            "ALP": R(147, 163, 0),
            "TBIL": R(0.3, 0.5, 1),
            "ALB": R(2.7, 3.0, 1),
        },
    ),
    Scenario(
        code="granulomatosis-with-polyangiitis",
        name="Granulomatosis with polyangiitis",
        group="weak",
        orpha_code="ORPHA:900",
        overrides={
            "HGB": R(10.0, 11.0, 1),
            "MCH": R(28.3, 31.2, 1),
            "WBC": R(15.8, 17.5, 1),
            "PLT": R(437, 483, 0),
            "RDW": R(12.5, 13.8, 1),
            "NEUT_PCT": R(83.6, 92.4, 1),
            "LYMPH_PCT": R(14.2, 15.8, 1),
            "MONO_PCT": R(6.2, 6.8, 1),
            "EOS_PCT": R(2.9, 3.1, 1),
            "NA": R(131, 145, 0),
            "K": R(5.5, 6.1, 1),
            "HCO3": R(27, 29, 0),
            "BUN": R(44, 48, 0),
            "CREA": R(2.57, 2.83, 2),
            "GLU": R(86, 94, 0),
            "CA": R(9.3, 10.3, 1),
            "PHOS": R(3.4, 3.7, 1),
            "ALT": R(21, 24, 0),
            "ALP": R(74, 81, 0),
            "TBIL": R(0.6, 0.8, 1),
            "ALB": R(2.5, 2.7, 1),
            "U_RBC": R(4, 6, 0),
            "U_WBC": R(14, 16, 0),
        },
    ),
)

SCENARIOS: dict[str, Scenario] = {scenario.code: scenario for scenario in (HEALTHY, *DISEASES)}


def scenario_weights(age: int | None = None) -> dict[str, float]:
    eligible = [d for d in DISEASES if d.min_age is None or (age is not None and age >= d.min_age)]
    disease_weight = (1 - HEALTHY_WEIGHT) / len(eligible)
    return {HEALTHY.code: HEALTHY_WEIGHT} | {d.code: disease_weight for d in eligible}


def pick_scenario(rng: Random, age: int | None = None) -> Scenario:
    weights = scenario_weights(age)
    [code] = rng.choices(list(weights), weights=list(weights.values()))
    return SCENARIOS[code]


def draw(rng: Random, scenario: Scenario = HEALTHY, sex: str | None = None) -> LabDraw:
    ranges = {**HEALTHY_RANGES, **SEX_RANGES.get(sex or "", {}), **scenario.overrides}
    values = {code: _sample(rng, value_range) for code, value_range in ranges.items()}
    fixed = set(scenario.overrides)
    _derive_red_cell_indices(values, ranges, fixed)
    _derive_differential(values, ranges, fixed)
    _derive_inr(values, ranges, fixed)
    result: LabDraw = dict(values)
    result.update(HEALTHY_FLAGS)
    result.update(scenario.flags)
    return result


def _sample(rng: Random, value_range: Range) -> float:
    margin = (value_range.high - value_range.low) * SAMPLE_MARGIN
    value = rng.triangular(value_range.low + margin, value_range.high - margin)
    return round(value, value_range.digits)


def _set(
    values: dict[str, float], ranges: Mapping[str, Range], fixed: set[str], code: str, value: float
) -> None:
    if code not in fixed:
        values[code] = round(value, ranges[code].digits)


def _derive_red_cell_indices(
    values: dict[str, float], ranges: Mapping[str, Range], fixed: set[str]
) -> None:
    _set(values, ranges, fixed, "RBC", values["HGB"] / values["MCH"] * 10)
    _set(values, ranges, fixed, "HCT", values["HGB"] / values["MCHC"] * 100)
    _set(values, ranges, fixed, "MCV", values["HCT"] / values["RBC"] * 10)


def _derive_inr(values: dict[str, float], ranges: Mapping[str, Range], fixed: set[str]) -> None:
    if "INR" in fixed:
        _set(values, ranges, fixed, "PT", values["INR"] * NORMAL_PT_SECONDS)
    else:
        _set(values, ranges, fixed, "INR", values["PT"] / NORMAL_PT_SECONDS)


def _derive_differential(
    values: dict[str, float], ranges: Mapping[str, Range], fixed: set[str]
) -> None:
    if REMAINDER not in fixed:
        others = sum(values[code] for code in DIFFERENTIAL if code != REMAINDER)
        _set(values, ranges, fixed, REMAINDER, max(100 - others, 0))
    else:
        free = [code for code in DIFFERENTIAL if code not in fixed]
        fixed_share = sum(values[code] for code in DIFFERENTIAL if code in fixed)
        free_share = sum(values[code] for code in free)
        if free_share > 0:
            scale = max(100 - fixed_share, 0) / free_share
            for code in free:
                _set(values, ranges, fixed, code, values[code] * scale)
    total = sum(values[code] for code in DIFFERENTIAL)
    if total > 100:
        for code in DIFFERENTIAL:
            values[code] = round(values[code] * 100 / total, ranges[code].digits)
    for percent_code, absolute_code in DIFFERENTIAL.items():
        if absolute_code is not None:
            _set(values, ranges, fixed, absolute_code, values["WBC"] * values[percent_code] / 100)
