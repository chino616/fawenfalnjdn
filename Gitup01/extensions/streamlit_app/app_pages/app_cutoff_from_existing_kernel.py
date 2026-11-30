"""Profile signed Wilson coefficients and report all allowed cutoff bands."""
from itertools import combinations
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import streamlit as st

from analysis.statistics.confidence import CL_TO_DCHI2_1DOF
from physics.theory.li2026.operators import LI2026_OPERATOR_SPECS
from ..adapters.artifacts import csv_bytes, json_text, png_bytes, save_bundle
from ..adapters.controls import choose_paths, load_runs
from ..adapters.kernels import DATASETS
from ..adapters.statistics import scan_cutoff
from ..adapters.wilson import FLAVOR_MODES, operator_label


PAGE_TITLE = "Cutoff limits"
PAGE_GROUP = "Chi-square / Constraints"
PAGE_ORDER = 55
PAGE_DESCRIPTION = "Use saved Fast kernels to profile one operator at a time."


GROUPS = {"+".join(group): group for size in range(1, len(DATASETS) + 1) for group in combinations(DATASETS, size)}
DEFAULT_RANGES = {5: 1e-6, 6: 1e-5, 7: 1e-4, 8: 1e-3}


def _ranges(operators, manual):
    bounds = {operator_label(key): (-DEFAULT_RANGES[key[0]], DEFAULT_RANGES[key[0]]) for key in operators}
    valid = {operator_label(spec.key) for spec in LI2026_OPERATOR_SPECS}
    for number, raw in enumerate(manual.splitlines(), 1):
        line = raw.partition("#")[0].strip()
        if not line:
            continue
        fields = [part.strip() for part in line.split(";")]
        if len(fields) != 3 or fields[0] not in valid:
            raise ValueError(f"Line {number}: expected operator; lower; upper")
        low, high = map(float, fields[1:])
        if not np.isfinite(low) or not np.isfinite(high) or low >= high:
            raise ValueError(f"Line {number}: select finite bounds with lower < upper")
        bounds[fields[0]] = low, high
    return bounds


def _grid(low, high, points):
    values = np.linspace(low, high, points)
    if low < 0 < high:
        values = np.unique(np.append(values, 0.0))
    return values


def _calculate(runs, groups, operators, bounds, *, points, mode, auto, coupling, ar_method, ar_errors, refine):
    results, summaries, grid_rows = {}, [], []
    progress = st.progress(0)
    for index, (group, key) in enumerate(((g, key) for g in groups for key in operators), 1):
        data = {name: runs[name] for name in GROUPS[group]}
        label = operator_label(key)
        low, high = bounds[label]
        attempts = 4 if auto else 1
        for attempt in range(attempts):
            x = _grid(low, high, points)
            result, chi2 = scan_cutoff(data, key, x, mode, coupling=coupling, ar_method=ar_method,
                                       ar_errors=ar_errors, refine=refine)
            if all(level["status"] != "range open" for level in result["levels"]):
                break
            low, high = 2 * low, 2 * high
        run_label = f"{group} · {label}"
        results[run_label] = result, x, chi2
        for level in result["levels"]:
            summaries.append({
                "experiment_group": group, "operator_label": label, "dimension": key[0],
                "confidence": level["confidence"], "status": level["status"], "bestfit": result["bestfit"],
                "chi2_min": result["chi2_min"], "global_min_GeV": level["global_min_GeV"],
                "sm_connected_min_GeV": level["sm_connected_min_GeV"],
            })
        grid_rows.extend({"experiment_group": group, "operator_label": label, "coefficient": z, "chi2": c,
                          "delta_chi2": c - result["chi2_min"]} for z, c in zip(x, chi2))
        progress.progress(index / (len(groups) * len(operators)), text=run_label)
    return results, pd.DataFrame(summaries), pd.DataFrame(grid_rows)


def _plot_scan(x, chi2, details):
    figure, axis = plt.subplots()
    axis.plot(x, chi2 - details["chi2_min"])
    axis.axvline(details["bestfit"], linestyle=":", label="Best fit")
    for level, threshold in CL_TO_DCHI2_1DOF.items():
        axis.axhline(threshold, linestyle="--", label=f"{level:.0%}")
    axis.legend()
    axis.set(xlabel="Signed Wilson coefficient", ylabel="Δχ²")
    return figure


def _plot_limits(frame):
    level = st.selectbox("Confidence level", tuple(CL_TO_DCHI2_1DOF), format_func=lambda value: f"{value:.0%}")
    choice = st.radio("Cutoff column", ("All intervals", "SM-connected interval"), horizontal=True)
    column = "global_min_GeV" if choice == "All intervals" else "sm_connected_min_GeV"
    rows = frame.loc[frame["confidence"] == level]
    group = st.selectbox("Experiment group", tuple(rows["experiment_group"].unique()))
    view = rows.loc[rows["experiment_group"] == group].dropna(subset=[column])
    if view.empty:
        st.info("This selection has no finite cutoff in the completed confidence intervals.")
        return None
    fig, axis = plt.subplots()
    axis.barh(view["operator_label"], view[column] / 1000.0)
    axis.set(xlabel="Cutoff lower bound [TeV]")
    return fig


def render_page(context):
    context.render_page_header(PAGE_TITLE, PAGE_DESCRIPTION)
    if st.radio("Mode", ("Run scan", "Open saved summary"), horizontal=True) == "Open saved summary":
        path = st.text_input("Path to summary CSV")
        if st.button("Load saved summary"):
            try:
                summary = pd.read_csv(Path(path).expanduser())
                st.session_state["cutoff_saved_summary"] = summary
            except (OSError, ValueError) as error:
                st.error(str(error))
        if "cutoff_saved_summary" in st.session_state:
            st.dataframe(st.session_state["cutoff_saved_summary"], hide_index=True)
        return

    specs = [spec.key for spec in LI2026_OPERATOR_SPECS]
    groups = st.multiselect("Experiment groups", list(GROUPS), default=[DATASETS[0]])
    operators = st.multiselect("Operators included in scans", specs, default=[(6, 1, "u")], format_func=operator_label)
    datasets = [dataset for dataset in DATASETS if any(dataset in GROUPS[group] for group in groups)]
    paths = choose_paths(context, datasets, "cutoff_pick")
    mode = st.selectbox("NP injection flavor", FLAVOR_MODES, index=1)
    with st.expander("Scan range and likelihood settings", expanded=True):
        range_mode = st.radio("Final range mode", ("Automatic expansion", "Manual range"), horizontal=True)
        manual = st.text_area("Manual ranges, one per line", placeholder="C(6,1)_u; -5e-6; 5e-6") if range_mode == "Manual range" else ""
        points = int(st.number_input("Scan grid points", min_value=11, max_value=4001, value=201, step=2))
        refine = st.checkbox("Refine global minimum", value=True)
        coupling = float(st.number_input("UV coupling magnitude", min_value=1e-12, value=1.0, format="%.6g"))
        ar_method = st.selectbox("Ar profile method", ("IRLS", "Bounded"))
        ar_errors = st.selectbox("Ar error mode", ("piecewise_asym", "average", "max"))
    preview = st.button("Preview Δχ²")
    final = st.button("Run selected cutoff scan", type="primary")
    if preview or final:
        try:
            if not operators or not groups:
                raise ValueError("Select one or more groups and operators")
            runs = load_runs(context, paths)
            data = _calculate(runs, groups, operators, _ranges(operators, manual), points=points if final else 31,
                              mode=mode, auto=final and range_mode == "Automatic expansion", coupling=coupling,
                              ar_method=ar_method, ar_errors=ar_errors, refine=refine and final)
            metadata = {
                "kind": "final" if final else "preview", "mode": mode, "UV_coupling": coupling,
                "Ar_profile": ar_method, "Ar_errors": ar_errors, "range_mode": range_mode,
                "confidence_model": "Nominal 1-dof Δχ²; independent experiment pulls",
                "kernels": {key: {"file": str(run.path), "fingerprint": run.fingerprint, "numerics": run.numerics,
                                  "physics_fingerprint": run.experiment.physics_fingerprint,
                                  "analysis_fingerprint": run.experiment.analysis_fingerprint}
                            for key, run in runs.items()},
                "intervals": {key: result[0] for key, result in data[0].items()},
            }
            st.session_state["cutoff_results"] = data, metadata
        except (OSError, ValueError, KeyError, RuntimeError, TypeError) as error:
            st.error(str(error))

    if "cutoff_results" not in st.session_state:
        return
    (results, summaries, grids), metadata = st.session_state["cutoff_results"]
    scan_tab, summary_tab, chart_tab, artifacts_tab = st.tabs(("Δχ²", "Confidence intervals", "Summary plots", "Outputs"))
    with scan_tab:
        label = st.selectbox("Scan result", list(results))
        details, x, chi2 = results[label]
        figure = _plot_scan(x, chi2, details)
        st.pyplot(figure)
        curve = png_bytes(figure)
        plt.close(figure)
    with summary_tab:
        st.dataframe(summaries, hide_index=True)
        st.json(details)
    with chart_tab:
        figure = _plot_limits(summaries)
        bars = None
        if figure is not None:
            st.pyplot(figure)
            bars = png_bytes(figure)
            plt.close(figure)
    with artifacts_tab:
        st.json({k: v for k, v in metadata.items() if k != "intervals"})
        st.download_button("Download summary CSV", csv_bytes(summaries), "summary.csv")
        st.download_button("Download scan grids CSV", csv_bytes(grids), "grids.csv")
        if st.button("Save scan artifacts"):
            files = {"summary.csv": csv_bytes(summaries), "grids.csv": csv_bytes(grids),
                     "scan.json": json_text(metadata), "selected_scan.png": curve}
            if bars is not None:
                files["selected_cutoffs.png"] = bars
            try:
                st.success(str(save_bundle(context.output_dir / "cutoffs", metadata["kind"], files)))
            except OSError as error:
                st.error(str(error))

