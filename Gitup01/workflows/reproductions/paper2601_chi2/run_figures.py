"""Recalculate arXiv:2601.19883v2 Figs. 3 and 4 for configurable experiment groups."""
import argparse
import csv
from dataclasses import asdict
from pathlib import Path
import os
import platform

import numpy as np

from group_statistics import ROOT, fit_cutoff, fit_plane, read_groups
from figure_models import INPUTS, SAMPLES, VECTORS, FigureModels
from figure_plots import cutoff_plot, load_theme, vector_plot
from cutoff_paths import read, sha, write_json
from physics.theory.li2026.operators import LI2026_OPERATOR_SPECS
from common.foundation.constants import G_F
from validate_results import group_polygons, mask_from_outlines

HERE = Path(__file__).resolve().parent
PAPER = ROOT / "docs/references/General_CEvNS/2601.19883v2.pdf"
THEME = ROOT / "src/analysis/visualization/themes/PAPER_THEME.json"


def csv_rows(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def write_csv(path, rows):
    with path.open("w", encoding="utf8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def paper_data(path):
    if path is None:
        return {}, {}, {}
    paths = [path / name for name in ("PROVENANCE.json", "fig3_plotted_limits.csv", "fig4_plotted_polygons.csv")]
    if read(paths[0])["source_sha256"] != sha(PAPER):
        raise ValueError("Graphical reference must come from the repository copy of arXiv:2601.19883v2")
    bars = {(r["experiment"], r["operator"]): float(r["lambda_GeV_from_plotted_height"])
            for r in csv_rows(paths[1])}
    vertices = csv_rows(paths[2])
    polygons = {}
    for name in {r["experiment"] for r in vertices}:
        polygons[name] = group_polygons([r for r in vertices if r["experiment"] == name],
                                        "polygon", "epsilon_ee_uV", "epsilon_ee_dV")
    return bars, polygons, {str(p): sha(p) for p in paths}


def matched_reference(group, defaults):
    matches = [reference.id for reference in defaults if set(reference.members) == set(group.members)]
    return matches[0] if matches else None


def fit_group_cutoffs(output, models, group, axis, reference, bars):
    rows, records = [], []
    scans = {}
    for spec in LI2026_OPERATOR_SPECS:
        key = spec.key
        methods, treatment = models.cutoff(group, key, "refined")
        fit, objective = fit_cutoff(methods, spec.dimension)
        confidence = fit["confidence"]["90"]
        limit = confidence.get("global_GeV")
        same_solar_kernel = key in VECTORS and all(name not in models.ground["baseline"] for name in group.members)
        baseline_limit = None
        if not same_solar_kernel:
            baseline_methods, _ = models.cutoff(group, key, "baseline")
            baseline_fit, _ = fit_cutoff(baseline_methods, spec.dimension)
            baseline_limit = baseline_fit["confidence"]["90"].get("global_GeV")
        refined_difference = None if limit is None or baseline_limit is None else 100 * (limit / baseline_limit - 1)
        if key in VECTORS:
            x = np.array([-.53, -.12, 0., .24, .38])
            points = np.zeros((len(x), 2))
            points[:, VECTORS.index(key)] = -x
            same_coefficient = x * (np.sqrt(2) * G_F) / objective.coefficient_scale
            np.testing.assert_allclose(objective(same_coefficient), axis.cost(points), atol=1e-9, rtol=1e-10)
        pdf_id = f"O{key[0]}{key[2]}_{key[1]}"
        paper = bars.get((reference, pdf_id))
        is_dim8 = spec.dimension == 8
        status = ("dim8_PSD_unresolved_control" if is_dim8 else
                  "fixed_SM_solar_state_control" if "control" in treatment else "local_model")
        row = {
            "group": group.id, "operator": spec.name, "dimension": spec.dimension,
            "coefficient_unit": f"GeV^{4 - spec.dimension}",
            "flavor": "ee" if spec.lepton_number == "LNC" else "e_mu_transition",
            "threshold": confidence["threshold"], "chi2_min": fit["chi2_min"], "status": confidence["status"],
            "global_GeV": limit, "positive_GeV": confidence.get("positive_GeV"),
            "negative_GeV": confidence.get("negative_GeV"), "sm_connected_GeV": confidence.get("sm_connected_GeV"),
            "baseline_GeV": baseline_limit, "refinement_percent": refined_difference,
            "refinement_status": ("ONE_SOLAR_VECTOR_KERNEL" if same_solar_kernel
                                  else "REVIEW" if refined_difference is not None and abs(refined_difference) > .5
                                  else "CHECKED"),
            "paper_bar_GeV": paper,
            "difference_percent": None if limit is None or paper is None else 100 * (limit / paper - 1),
            "physical_status": status, "propagation_or_forward": treatment,
            "least_squares_max_error": fit["max_least_squares_abs_error"],
        }
        x = fit.pop("grid_x")
        chi2 = fit.pop("chi2_grid")
        scans[pdf_id + "_coefficient"] = x * fit["coefficient_scale"]
        scans[pdf_id + "_chi2"] = chi2
        rows.append(row)
        records.append({**row, "fit": fit})
    np.savez_compressed(output / f"Fig3_scans_{group.id}.npz", **scans)
    return rows, records


def save_plane(output, plane, fit, polygons):
    arrays = {}
    report = {key: value for key, value in fit.items() if key != "views"}
    report["views"] = {}
    for name, view in fit["views"].items():
        arrays.update({f"{name}_{key}": value for key, value in view["arrays"].items()})
        report["views"][name] = {key: value for key, value in view.items() if key != "arrays"}
    if polygons:
        surface = fit["views"]["paper_window"]["arrays"]
        x, y = np.meshgrid(surface["x"], surface["y"])
        points = np.column_stack([x.ravel(), y.ravel()])
        paper_mask = mask_from_outlines(polygons, points).reshape(x.shape)
        own = surface["allowed_90"]
        arrays["paper_digitized_allowed_90"] = paper_mask
        report["paper_graphical_comparison"] = {
            "intersection_over_union": float((own & paper_mask).sum() / (own | paper_mask).sum()),
            "paper_allowed_fraction": float(paper_mask.mean()),
        }
    np.savez_compressed(output / f"Fig4_surface_{plane.analysis}.npz", **arrays)
    return report


def run(output, config, inputs, reference, grid_size):
    groups = read_groups(config, SAMPLES)
    defaults = read_groups(HERE / "groups.json", SAMPLES)
    bars, polygons, sources = paper_data(reference)
    theme = load_theme(THEME)
    for group in groups:
        theme.bar_style(group.color)
    output = output.resolve()
    output.mkdir(parents=True)
    os.environ.setdefault("NUMBA_CACHE_DIR", str(output / "cache"))
    models = FigureModels(inputs.resolve())
    sources.update(models.sources)
    for path in (PAPER, config, THEME, *HERE.glob("figure_*.py"), HERE / "group_statistics.py",
                 HERE / "run_figures.py", HERE / "groups.json",
                 HERE.parent / "cutoff_scales/inference.py", HERE.parent / "cutoff_scales/model_adapters.py",
                 HERE.parent / "cutoff_scales/run_joint.py", HERE.parent / "two_d_benchmark/models.py",
                 HERE.parent / "two_d_benchmark/plane_inference.py", ROOT / "extensions/snudd/scan.py"):
        sources[str(path.resolve())] = sha(path)
    fits, reports, cutoff_rows, cutoff_records = {}, {}, [], []
    for group in groups:
        reference_id = matched_reference(group, defaults)
        plane = models.plane(group)
        fits[group.id] = fit_plane(plane, grid_size)
        reports[group.id] = save_plane(output, plane, fits[group.id], polygons.get(reference_id))
        print(f"{group.id} Fig. 4: chi2_min={fits[group.id]['chi2_min']:.8g}", flush=True)
        rows, records = fit_group_cutoffs(output, models, group, plane, reference_id, bars)
        cutoff_rows.extend(rows)
        cutoff_records.extend(records)
        print(f"{group.id} Fig. 3: {len(rows)} single-operator fits", flush=True)
    cutoff_plot(output, groups, LI2026_OPERATOR_SPECS, cutoff_rows, theme)
    vector_plot(output, groups, fits, theme)
    write_csv(output / "Fig3_limits.csv", cutoff_rows)
    write_json(output / "Fig3_intervals.json", cutoff_records)
    write_json(output / "Fig4_contours.json", reports)
    write_json(output / "RUN.json", {
        "groups": [asdict(group) for group in groups],
        "grid_size": grid_size,
        "likelihood": "sum absolute profiled chi2 at shared parameters; independent Gaussian pulls",
        "flavor": "real ee for LNC; local e-mu transition convention for LNV",
        "solar": "pointwise SNuDD v3.4.1 for ee vector; fixed SM state for the other operators; flat XENONnT tail",
        "theme": theme.cfg["version"], "python": platform.python_version(), "sources_sha256": sources,
    })
    (output / "README.md").write_text(
        "# arXiv:2601.19883v2 Figs. 3 and 4 local-model recalculation\n\n"
        "[Fig. 3](Fig3_Cutoff_Scales.pdf) · [signed limits](Fig3_limits.csv) · "
        "[full allowed intervals](Fig3_intervals.json)\n\n"
        "[Fig. 4](Fig4_Vector_NSI.pdf) · [minima and contours](Fig4_contours.json) · "
        "[groups and input hashes](RUN.json)\n\n"
        "Nominal 90% thresholds are 2.71 and 4.61. Fig. 3 uses the full signed coefficient "
        "allowed set with unit coupling. Fig. 4 uses the absolute minimum over the enclosed "
        "search domain for each group. Each NPZ contains the actual scan coordinates and chi-square. "
        "Fig. 4 surfaces ending in `conditioned` use the transform in the corresponding contour record.\n\n"
        "Hatched bars are model controls. The solar non-vector scan uses a fixed SM state. "
        "Dimension-8 native pointwise positivity and equivalence to the authors' model remain unresolved. "
        "Paper comparisons use extracted graphical geometry.\n",
        encoding="utf8",
    )
    print(output, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True, help="new run directory")
    parser.add_argument("--config", type=Path, default=HERE / "groups.json")
    parser.add_argument("--inputs", type=Path, default=INPUTS, help="registered pre-fit input bundle")
    parser.add_argument("--reference", type=Path, help="optional geometric reference extracted from the paper")
    parser.add_argument("--grid-size", type=int, default=401, help="odd number of points on each 2D axis")
    args = parser.parse_args()
    if args.grid_size < 101 or args.grid_size % 2 == 0:
        parser.error("--grid-size must be odd and at least 101")
    run(args.output, args.config, args.inputs, args.reference, args.grid_size)
