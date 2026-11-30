"""Profile two coefficients with single- and combined-experiment likelihoods."""
import matplotlib.pyplot as plt
import numpy as np
import streamlit as st

from analysis.statistics.confidence import CL_TO_DCHI2_2DOF
from physics.theory.li2026.operators import LI2026_OPERATOR_SPECS
from ..adapters.artifacts import plane_files, plane_table, read_plane, save_bundle
from ..adapters.controls import choose_paths, load_runs
from ..adapters.kernels import DATASETS
from ..adapters.statistics import all_nsi_planes, nsi_directions, scan_plane
from ..adapters.wilson import FLAVOR_MODES, operator_label


PAGE_TITLE = "2D chi2"
PAGE_GROUP = "Chi-square / Constraints"
PAGE_ORDER = 50
PAGE_DESCRIPTION = "Scan a coefficient plane, run the 14 NSI planes, or read saved grids."


def _figure(result, labels):
    figure, ax = plt.subplots()
    x, y, delta = result.x_values, result.y_values, result.dchi2_grid
    image = ax.pcolormesh(x, y, delta, shading="auto")
    levels = [value for value in CL_TO_DCHI2_2DOF.values() if delta.min() < value < delta.max()]
    if levels:
        contours = ax.contour(x, y, delta, levels=levels, colors="white")
        ax.clabel(contours, fmt="%.2f")
    ax.scatter([result.bestfit_x], [result.bestfit_y], marker="x", color="black", label="Grid minimum")
    ax.set(xlabel=labels[0], ylabel=labels[1])
    ax.legend()
    figure.colorbar(image, ax=ax, label="Δχ²")
    return figure


def _axis_range(label, default):
    left, right = st.columns(2)
    low = left.number_input(f"{label} minimum", value=-default, format="%.6g")
    high = right.number_input(f"{label} maximum", value=default, format="%.6g")
    return low, high


def _metadata(name, result, profiles, labels, runs, **settings):
    return {
        "label": name, "axes": labels, "axis_settings": settings,
        "bestfit_x": result.bestfit_x, "bestfit_y": result.bestfit_y, "chi2_min": result.chi2_min,
        "nominal_thresholds": CL_TO_DCHI2_2DOF, "profiles": profiles,
        "kernels": {k: {"fingerprint": runs[k].fingerprint, "file": str(runs[k].path),
                        "physics_fingerprint": runs[k].experiment.physics_fingerprint,
                        "analysis_fingerprint": runs[k].experiment.analysis_fingerprint,
                        "numerics": runs[k].numerics} for k in profiles},
    }


def _run_interactive(context, complete):
    datasets = DATASETS if complete else st.multiselect("Experiments", DATASETS, default=[DATASETS[0]], key="plane_datasets")
    paths = choose_paths(context, datasets, "plane_pick")
    points = int(st.number_input("Grid points per axis", min_value=5, max_value=401, value=51, step=2))
    if complete:
        st.caption("Three single, three pair and one triple combination, for each of the two NSI planes.")
    else:
        axis = st.radio("Axis mode", ("Wilson coefficients", "Linear combination", "NSI epsilon uV/dV"), horizontal=True)
        mode = st.selectbox("NP injection", FLAVOR_MODES, index=1)
        if axis == "NSI epsilon uV/dV":
            directions, labels = nsi_directions(), ("εuV", "εdV")
        else:
            specs = [spec.key for spec in LI2026_OPERATOR_SPECS]
            a = st.selectbox("Operator A", specs, index=1, format_func=operator_label)
            b = st.selectbox("Operator B", specs, index=2, format_func=operator_label)
            labels = (operator_label(a), operator_label(b))
            directions = {a: (1.0, 0.0), b: (0.0, 1.0)}
            if axis == "Linear combination":
                st.caption("Enter the inverse transform from plotted x, y to Wilson coefficients.")
                directions = {key: tuple(st.number_input(f"{operator_label(key)} from {name}", value=value, format="%.6g")
                                         for name, value in zip(("x", "y"), factors))
                              for key, factors in directions.items()}
                labels = ("x", "y")
        default = 1.0 if axis == "NSI epsilon uV/dV" else 1e-5
        x_range, y_range = _axis_range("x", default), _axis_range("y", default)
    if st.button("Run complete NSI workflow" if complete else "Run 2D chi-square scan"):
        try:
            if not datasets:
                raise ValueError("Select at least one experiment")
            runs = load_runs(context, paths)
            with st.spinner("Profiling the selected experiments"):
                if complete:
                    result = {}
                    for name, (plane, profiles) in all_nsi_planes(runs, points).items():
                        labels = ("εee dV", "εee uV") if name.endswith("_ee") else ("εee uV", "εμμ uV")
                        result[name] = plane, _metadata(name, plane, profiles, labels, runs, mode="complete NSI")
                else:
                    if len(directions) != 2 or abs(np.linalg.det(list(directions.values()))) == 0:
                        raise ValueError("Select distinct operators and an invertible axis transform")
                    if x_range[0] >= x_range[1] or y_range[0] >= y_range[1]:
                        raise ValueError("Each axis minimum must be less than its maximum")
                    x, y = np.linspace(*x_range, points), np.linspace(*y_range, points)
                    plane, profiles = scan_plane(runs, x, y, directions, mode)
                    name = "+".join(datasets)
                    result = {name: (plane, _metadata(name, plane, profiles, labels, runs, mode=axis, flavor=mode,
                                                      directions={operator_label(k): v for k, v in directions.items()}))}
            st.session_state["plane_results"] = result
        except (OSError, ValueError, KeyError, RuntimeError, TypeError) as error:
            st.error(str(error))


def render_page(context):
    context.render_page_header(PAGE_TITLE, PAGE_DESCRIPTION)
    workflow = st.radio("Workflow", ("New plane", "Complete NSI", "Open saved grid"), horizontal=True)
    if workflow == "Open saved grid":
        path = st.text_input("Path to plane NPZ or summary JSON")
        if st.button("Load saved grid"):
            try:
                result, record = read_plane(path)
                st.session_state["plane_results"] = {record["label"]: (result, record)}
            except (OSError, ValueError, KeyError, RuntimeError, TypeError) as error:
                st.error(str(error))
    else:
        _run_interactive(context, workflow == "Complete NSI")

    results = st.session_state.get("plane_results", {})
    if not results:
        return
    selected = st.selectbox("Result", list(results))
    result, record = results[selected]
    fig = _figure(result, record["axes"])
    st.pyplot(fig)
    files = plane_files(result, record, fig)
    plt.close(fig)
    with st.expander("Best fit and run settings"):
        st.json(record)
    with st.expander("Preview grid"):
        st.dataframe(plane_table(result), hide_index=True)
    st.download_button("Download grid CSV", files["plane.csv"], "plane.csv")
    st.download_button("Download plot PNG", files["contours.png"], "contours.png")
    if st.button("Save all displayed results"):
        try:
            all_files = {}
            for number, (name, (plane, metadata)) in enumerate(results.items(), 1):
                figure = _figure(plane, metadata["axes"])
                all_files.update({f"{number:02d}-{file}": value
                                  for file, value in plane_files(plane, metadata, figure).items()})
                plt.close(figure)
            st.success(str(save_bundle(context.output_dir / "chi2_2d", "planes", all_files)))
        except OSError as error:
            st.error(str(error))
