"""Convert signed dimensionful confidence intervals to cutoff bands."""
from math import isfinite


def cutoff_band(interval, *, dimension, coupling=1.0):
    if dimension <= 4 or not isfinite(coupling) or coupling <= 0:
        raise ValueError("A cutoff requires dimension > 4 and a positive finite coupling")
    left, right = float(interval["left"]), float(interval["right"])
    if not (isfinite(left) and isfinite(right) and left <= right):
        raise ValueError("Invalid coefficient interval")
    outer = max(abs(left), abs(right))
    inner = 0.0 if left <= 0 <= right else min(abs(left), abs(right))
    complete = interval["closed_left"] and interval["closed_right"]
    power = 1.0 / (dimension - 4)
    return {
        "lambda_min_GeV": (coupling / outer) ** power if complete and outer > 0 else None,
        "lambda_max_GeV": (coupling / inner) ** power if complete and inner > 0 else None,
        "unbounded_above": complete and inner == 0,
        "scan_open": not complete,
        "contains_sm": left <= 0 <= right,
    }
