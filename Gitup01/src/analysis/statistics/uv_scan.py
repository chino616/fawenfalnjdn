"""Profile experimental likelihoods along an explicit UV model parameterization."""

from dataclasses import dataclass
from typing import Callable

import numpy as np

from common.contracts.parameters import TheoryPoint
from experiments.runtime import compile_experiment, evaluate_experiment, predict_experiment
from .confidence import CL_TO_DCHI2_1DOF, CL_TO_DCHI2_2DOF, extract_intervals
from .scans import Scan1DResult, Scan2DResult, scan_grid_1d, scan_grid_2d


@dataclass(frozen=True)
class UVScanResult:
    scan: Scan1DResult | Scan2DResult
    threshold: float
    accepted: np.ndarray
    intervals: tuple[dict, ...] = ()
    touches_scan_edge: bool = False


def scan_uv(
    experiments,
    point_at: Callable[..., TheoryPoint],
    x,
    y=None,
    *,
    confidence=0.90,
    backend="fast",
    numerics=None,
) -> UVScanResult:
    """Profile one or two UV parameters with one compiled kernel per dataset.

    The callback evaluates the physical UV parameters at every grid point,
    including nonlinear mass dependence. Thresholds are nominal likelihood-ratio
    thresholds and the minimum is taken over the supplied grid.
    """
    if backend not in ("slow", "fast"):
        raise ValueError("Expected backend='slow' or 'fast'")
    experiments = tuple(experiments)
    ids = {experiment.dataset_id for experiment in experiments}
    if not ids or len(ids) != len(experiments):
        raise ValueError("Supply one or more distinct experiment datasets")
    thresholds = CL_TO_DCHI2_1DOF if y is None else CL_TO_DCHI2_2DOF
    if confidence not in thresholds:
        raise ValueError(f"Available nominal confidence levels: {tuple(thresholds)}")
    threshold = thresholds[confidence]
    axes = []
    for grid in (x,) if y is None else (x, y):
        axis = np.asarray(grid, dtype=float)
        if axis.ndim != 1 or axis.size < 2 or not np.all(np.isfinite(axis)) or not np.all(np.diff(axis) > 0):
            raise ValueError("Scan axes must be finite, strictly increasing one-dimensional grids")
        axes.append(axis)
    runs = []
    for experiment in experiments:
        settings = None if numerics is None else numerics.get(experiment.dataset_id)
        kernel = compile_experiment(experiment, numerics=settings) if backend == "fast" else None
        runs.append((experiment, settings, kernel))

    def chi2(*coordinates):
        point = point_at(*coordinates)
        if not isinstance(point, TheoryPoint):
            raise TypeError("The UV callback must return a TheoryPoint")
        total = 0.0
        for experiment, settings, kernel in runs:
            prediction = predict_experiment(
                experiment, parameters=point, backend=backend, numerics=settings, kernel=kernel,
            )
            total += evaluate_experiment(experiment, prediction).chi2
        if not np.isfinite(total):
            raise ValueError(f"Non-finite chi-square at UV parameters {coordinates}")
        return total

    if y is None:
        result = scan_grid_1d(axes[0], chi2)
        intervals, edge = extract_intervals(
            result.x, result.dchi2, threshold,
            root_func=lambda value: chi2(value) - result.chi2_min - threshold,
        )
        return UVScanResult(result, threshold, result.dchi2 <= threshold, tuple(intervals), edge)

    result = scan_grid_2d(*axes, chi2)
    accepted = result.dchi2_grid <= threshold
    edge = bool(accepted[0].any() or accepted[-1].any() or accepted[:, 0].any() or accepted[:, -1].any())
    return UVScanResult(result, threshold, accepted, touches_scan_edge=edge)
