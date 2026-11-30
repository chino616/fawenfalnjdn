"""Run COHERENT likelihood scans over coefficient-dependent Fast counts."""
from dataclasses import dataclass
from itertools import combinations

import numpy as np

from analysis.statistics.confidence import CL_TO_DCHI2_1DOF, delta_chi2, extract_intervals, refine_global_minimum
from analysis.statistics.cutoffs import cutoff_band
from analysis.statistics.profiling import (
    profile_ar2020_bounded, profile_ar2020_irls, profile_gaussian_one_pull, profile_gaussian_two_pull,
)
from analysis.statistics.scans import Scan2DResult, scan_grid_1d, scan_grid_2d
from analysis.statistics.parameters import VectorNSIParameters, vector_nsi_to_np_wilson

from .kernels import predict, predict_matrices


@dataclass(frozen=True)
class QuadraticCounts:
    constant: np.ndarray
    linear: tuple
    squares: tuple
    mixed: np.ndarray | None

    def evaluate(self, coordinates):
        counts = self.constant.copy()
        for axis, coordinate in enumerate(coordinates):
            counts += coordinate * self.linear[axis] + coordinate**2 * self.squares[axis]
        if self.mixed is not None:
            counts += coordinates[0] * coordinates[1] * self.mixed
        tolerance = 1e-12 * max(float(np.max(np.abs(counts))), float(np.max(self.constant)), 1e-30)
        if np.any(counts < -tolerance) or not np.all(np.isfinite(counts)):
            raise ValueError("The selected parameter domain contains invalid predicted event counts")
        return np.maximum(counts, 0.0)

    def is_flat(self):
        return all(np.allclose(term, 0.0, atol=32 * np.finfo(float).eps * max(np.max(self.constant), 1e-30), rtol=0)
                   for term in (*self.linear, *self.squares))


def _likelihood(run, ar_method, ar_errors):
    definition = run.experiment.definition
    settings = definition.statistics
    if settings is None or not settings.observed:
        raise ValueError(f"{definition.dataset_id} needs a bound package likelihood")
    observed = np.asarray(settings.observed)
    background = np.asarray(settings.background)
    variance_input = np.asarray(settings.uncertainty)
    lower, upper = np.asarray(settings.lower), np.asarray(settings.upper)
    widths = np.diff(definition.observation.edges) if settings.observable_unit == "counts/PE" else 1.0
    pulls = {"sigma_alpha": settings.signal_sigma, "sigma_beta": settings.background_sigma}
    if settings.kind == "gaussian_two_pull":
        return lambda counts: profile_gaussian_two_pull(counts / widths, observed, background, variance_input, **pulls)
    if settings.kind == "gaussian_one_pull":
        return lambda counts: profile_gaussian_one_pull(counts / widths, observed, variance_input, sigma_alpha=settings.signal_sigma)
    if settings.kind != "asymmetric_irls":
        raise ValueError(f"Unsupported package likelihood: {settings.kind}")
    profile = {"IRLS": profile_ar2020_irls, "Bounded": profile_ar2020_bounded}[ar_method]
    return lambda counts: profile(counts / widths, observed, background, lower, upper, **pulls, error_mode=ar_errors)


def make_objective(runs, coefficients_at, dimensions, mode, *, ar_method="IRLS", ar_errors="piecewise_asym"):
    """Use the exact real-parameter quadratic of the bound Fast model."""
    fits = {}
    for dataset, run in runs.items():
        baseline = predict(run, {})
        def counts_at(*coordinates):
            values = coefficients_at(*coordinates)
            if mode is None:
                return predict_matrices(run, values).counts
            return predict(run, values, mode, baseline=baseline).counts

        constant = baseline.counts
        linear, squares = [], []
        for axis in range(dimensions):
            basis = np.eye(dimensions)[axis]
            positive = counts_at(*basis)
            negative = counts_at(*(-basis))
            linear.append(0.5 * (positive - negative))
            squares.append(0.5 * (positive + negative) - constant)
        mixed = None
        if dimensions == 2:
            mixed_point = counts_at(1, 1)
            mixed = mixed_point - constant - sum(linear) - sum(squares)
        fits[dataset] = (QuadraticCounts(constant, tuple(linear), tuple(squares), mixed), _likelihood(run, ar_method, ar_errors))

    def objective(*coordinates):
        return sum(likelihood(model.evaluate(coordinates)).chi2 for model, likelihood in fits.values())

    def diagnostics(*coordinates):
        details = {}
        for dataset, (model, likelihood) in fits.items():
            profile = likelihood(model.evaluate(coordinates))
            details[dataset] = {"chi2": float(profile.chi2), "alpha": float(profile.alpha), "beta": float(profile.beta)}
        return details

    return objective, diagnostics, all(model.is_flat() for model, _ in fits.values())


def scan_plane(runs, x, y, directions, mode):
    x_scale, y_scale = max(abs(x)), max(abs(y))
    if not x_scale or not y_scale:
        raise ValueError("Each scan axis needs a nonzero range")

    def coefficients_at(xx, yy):
        coefficients = {}
        for key, factors in directions.items():
            coefficients[key] = xx * x_scale * factors[0] + yy * y_scale * factors[1]
        return coefficients

    objective, diagnostics, _ = make_objective(runs, coefficients_at, 2, mode)
    result = scan_grid_2d(x, y, lambda a, b: objective(a / x_scale, b / y_scale))
    return result, diagnostics(result.bestfit_x / x_scale, result.bestfit_y / y_scale)


def nsi_directions():
    u, d = (6, 1, "u"), (6, 1, "d")
    unit = vector_nsi_to_np_wilson(VectorNSIParameters(epsilon_ee_uV=1.0))[u][0, 0].real
    return {u: (unit, 0), d: (0, unit)}


def all_nsi_planes(runs, points):
    """Reuse six per-dataset grids to compute all fourteen planes."""
    names = tuple(runs)
    results = {}
    for flavor in ("ee", "mumu"):
        if flavor == "ee":
            x = y = np.linspace(-1.0, 1.0, points)
            def parameters(a, b):
                return VectorNSIParameters(epsilon_ee_dV=a, epsilon_ee_uV=b)
        else:
            x = np.linspace(-1.0, 0.8, points)
            y = np.linspace(-0.2, 0.5, points)
            def parameters(a, b):
                return VectorNSIParameters(epsilon_ee_uV=a, epsilon_mumu_uV=b)
        individual = {}
        for name in names:
            objective, diagnostics, _ = make_objective(
                {name: runs[name]}, lambda a, b: vector_nsi_to_np_wilson(parameters(a, b)), 2, None,
            )
            individual[name] = scan_grid_2d(x, y, objective), diagnostics
        for size in range(1, len(names) + 1):
            for group in combinations(names, size):
                grid = sum(individual[name][0].chi2_grid for name in group)
                row, col = np.unravel_index(np.argmin(grid), grid.shape)
                result = Scan2DResult(x, y, grid, delta_chi2(grid), float(x[col]), float(y[row]), float(grid[row, col]))
                best_components = {name: individual[name][1](result.bestfit_x, result.bestfit_y)[name] for name in group}
                results[f"{'+'.join(group)}_{flavor}"] = (result, best_components)
    return results


def scan_cutoff(runs, key, coordinates, mode, *, coupling, ar_method, ar_errors, refine=True):
    scale = max(abs(coordinates))
    grid = coordinates / scale
    objective, diagnostics, flat = make_objective(
        runs, lambda value: {key: value * scale}, 1, mode, ar_method=ar_method, ar_errors=ar_errors,
    )
    scan = scan_grid_1d(grid, objective)
    best, minimum = scan.bestfit, scan.chi2_min
    if refine and not flat:
        best, minimum, _ = refine_global_minimum(grid, scan.chi2, objective, scan_all_segments=False)
    sampled = dict(zip(grid, scan.chi2))
    sampled[best] = minimum
    confidence_grid, confidence_chi2 = np.asarray(sorted(sampled.items())).T
    levels = []
    for level, threshold in CL_TO_DCHI2_1DOF.items():
        allowed, open_edge = extract_intervals(
            confidence_grid, confidence_chi2 - minimum, threshold,
            root_func=lambda x: objective(x) - minimum - threshold,
        )
        bands = []
        for interval in allowed:
            interval = {**interval, "left": interval["left"] * scale, "right": interval["right"] * scale}
            bands.append({**interval, **cutoff_band(interval, dimension=key[0], coupling=coupling)})
        limits = [band["lambda_min_GeV"] for band in bands]
        sm_band = next((band for band in bands if band["contains_sm"]), None)
        levels.append({
            "confidence": level,
            "status": "flat" if flat else "range open" if open_edge else "closed",
            "global_min_GeV": min(limits) if limits and all(value is not None for value in limits) else None,
            "sm_connected_min_GeV": sm_band["lambda_min_GeV"] if sm_band else None,
            "bands": bands,
        })
    details = {"bestfit": float(best * scale), "chi2_min": float(minimum), "profiles": diagnostics(best), "levels": levels}
    return details, scan.chi2

