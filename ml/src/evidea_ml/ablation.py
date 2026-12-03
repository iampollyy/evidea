from collections.abc import Sequence

import numpy as np
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import StandardScaler

VARIANTS = {
    "baseline": "Deployed setup: first/last/min/max per lab, missing values kept, balanced weights",
    "standard_scaled": "Every feature standardised to zero mean and unit variance",
    "median_imputed": "Missing values replaced by the training median",
    "last_value_only": "Only the last value of each lab in the admission",
    "unweighted": "No class weights",
}
DROPPED_STATS = ("_first", "_min", "_max")


def variant(
    name: str, x: np.ndarray, features: Sequence[str]
) -> tuple[np.ndarray, dict[str, object]]:
    if name == "baseline":
        return x, {}
    if name == "standard_scaled":
        return StandardScaler().fit_transform(x), {}
    if name == "median_imputed":
        return SimpleImputer(strategy="median", keep_empty_features=True).fit_transform(x), {}
    if name == "last_value_only":
        keep = [index for index, f in enumerate(features) if not f.endswith(DROPPED_STATS)]
        return x[:, keep], {}
    if name == "unweighted":
        return x, {"class_weight": None}
    raise ValueError(f"unknown variant {name}")
