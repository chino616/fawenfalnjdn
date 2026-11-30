"""Build and inspect the Fast representation declared by each COHERENT package."""
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import streamlit as st

from ..adapters.artifacts import csv_bytes, json_text, png_bytes, save_bundle
from ..adapters.controls import choose_paths, load_runs
from ..adapters.kernels import DATASETS, build_kernel, open_experiment, predict, save_kernel
from ..adapters.wilson import FAST_WILSON_HANDOFF, FLAVOR_MODES, parse_coefficients


PAGE_TITLE = "Fast scan"
PAGE_GROUP = "Fast Scan Workflow"
PAGE_ORDER = 25
PAGE_DESCRIPTION = "Build, find and reconstruct experiment-bound Fast kernels."


def prediction_tables(prediction):
    axis = prediction.combined_prediction.axes[0]
    edges = axis.edges
    total = pd.DataFrame({"left": edges[:-1], "right": edges[1:], "events": prediction.counts})
    components = []
    for (source, isotope), values in prediction.combined_prediction.components.items():
        components.extend({"source": source, "isotope": isotope, "left": lo, "right": hi, "events": value}
                          for lo, hi, value in zip(edges[:-1], edges[1:], values))
    return total, pd.DataFrame(components)


def render_page(context):
    context.render_page_header(PAGE_TITLE, PAGE_DESCRIPTION)
    dataset = st.selectbox("COHERENT dataset", DATASETS, key="fast_dataset")
    build_tab, discover_tab, reconstruction_tab, metadata_tab = st.tabs(
        ["Build kernel", "Discover kernels", "Reconstruct events", "Metadata"]
    )
    with build_tab:
        name = st.radio("Grid preset", ["Package defaults", "Quick check", "Custom"], horizontal=True)
        try:
            experiment = open_experiment(dataset, context)
            settings = dict(experiment.definition.numerical_profiles["fast"])
            if name == "Quick check":
                settings = {k: (min(v, 5 if k != "n_enu" else 12) if k.startswith("n_") else v)
                            for k, v in settings.items()}
            if name == "Custom":
                settings = {k: (int(st.number_input(k, min_value=2, value=v, key=f"fast_{dataset}_{k}"))
                                if k.startswith("n_") else
                                float(st.number_input(k, min_value=0.001, value=float(v), key=f"fast_{dataset}_{k}")))
                            for k, v in settings.items()}
            else:
                st.json(settings)
            if st.button("Build kernel files"):
                with st.spinner(f"Building {dataset} Fast kernel"):
                    run = build_kernel(experiment, settings)
                    path = save_kernel(run, context.output_dir / "kernels")
                st.success(str(path))
        except (OSError, ValueError, KeyError, RuntimeError, TypeError) as error:
            st.error(str(error))
    with discover_tab:
        paths = choose_paths(context, (dataset,), "fast_pick")
    with reconstruction_tab:
        if FAST_WILSON_HANDOFF in st.session_state:
            st.session_state["fast_wc"] = st.session_state.pop(FAST_WILSON_HANDOFF)
        text = st.text_area("Wilson coefficients", placeholder="C(6,1)_u = 1e-7", key="fast_wc")
        mode = st.selectbox("NP injection", FLAVOR_MODES, key="fast_flavor")
        sm = st.checkbox("Include Standard Model", value=True, key="fast_sm")
        if st.button("Reconstruct event counts"):
            try:
                run = load_runs(context, paths)[dataset]
                coefficients = parse_coefficients(text)
                result = predict(run, coefficients, mode, include_sm=sm)
                metadata = {
                    "dataset": dataset, "kernel": str(run.path), "schema": run.schema,
                    "fingerprint": run.fingerprint, "physics_fingerprint": run.experiment.physics_fingerprint,
                    "numerics": run.numerics, "include_sm": sm, "flavor": mode, "wilson_text": text,
                    "observation_unit": result.combined_prediction.axes[0].unit,
                }
                st.session_state["fast_result"] = result, metadata
            except (OSError, ValueError, KeyError, RuntimeError, TypeError) as error:
                st.error(str(error))
        if "fast_result" in st.session_state:
            result, metadata = st.session_state["fast_result"]
            total, parts = prediction_tables(result)
            st.caption(metadata["dataset"])
            st.dataframe(total, hide_index=True)
            with st.expander("Source and isotope components"):
                st.dataframe(parts, hide_index=True)
            stack = st.checkbox("Stack by source component", value=True)
            fig, ax = plt.subplots()
            axis = result.combined_prediction.axes[0]
            edges = axis.edges
            if stack:
                bottom = np.zeros_like(result.counts)
                for source, rows in parts.groupby("source", sort=False):
                    counts = rows.groupby("left", sort=False)["events"].sum().to_numpy()
                    ax.bar(edges[:-1], counts, width=np.diff(edges), align="edge", bottom=bottom, label=source)
                    bottom += counts
                ax.legend()
            else:
                ax.stairs(result.counts, edges)
            ax.set(xlabel=f"{axis.name} [{axis.unit}]", ylabel="Events per bin")
            st.pyplot(fig)
            image = png_bytes(fig)
            plt.close(fig)
            st.download_button("Download counts CSV", csv_bytes(total), "counts.csv")
            st.download_button("Download plot PNG", image, "counts.png")
            if st.button("Save reconstruction artifacts"):
                files = {"counts.csv": csv_bytes(total), "components.csv": csv_bytes(parts),
                         "counts.png": image, "run.json": json_text(metadata)}
                try:
                    st.success(str(save_bundle(context.output_dir / "reconstruction", metadata["dataset"], files)))
                except OSError as error:
                    st.error(str(error))
    with metadata_tab:
        if "fast_result" in st.session_state:
            st.json(st.session_state["fast_result"][1])
