"""Run additional datasets with their own response and likelihood contracts."""
import matplotlib.pyplot as plt
import pandas as pd
import streamlit as st

from ..adapters.artifacts import csv_bytes, json_text, png_bytes, save_bundle
from ..adapters.other_experiments import CONUS_COORDINATES, SOLAR_SAMPLES, conus_point, prepare_solar, solar_point


PAGE_TITLE = "Other experiments"
PAGE_DESCRIPTION = "CONUS+ KKL Run 1, PandaX-4T and XENONnT predictions and fitted-signal statistics."
PAGE_GROUP = "Experiments"
PAGE_ORDER = 31
SOLAR_ANALYSES = (
    "Multibin SM (nuclear response)", "Multibin light vector (KN)",
    "Single-bin SM", "Single-bin electron NSI",
)


def _grid(default_recoil, default_energy):
    first, second = st.columns(2)
    n_er = first.number_input("Base recoil grid points", min_value=3, value=default_recoil, step=2)
    n_enu = second.number_input("Base neutrino-energy grid points", min_value=4, value=default_energy, step=4)
    return {"n_er": int(n_er), "n_enu": int(n_enu)}


def _conus_form():
    st.caption("Local response benchmark with digitized signed excess, mean errors and a 16.9% rate pull.")
    analysis = st.radio("Physics", ("SM", "Vector NSI"), horizontal=True)
    backend = st.radio("Backend", ("fast", "slow"), horizontal=True, key="conus_backend")
    numerics = _grid(81, 161)
    couplings = {}
    if analysis == "Vector NSI":
        with st.expander("Real vector NSI coefficients", expanded=True):
            for coordinate in CONUS_COORDINATES:
                couplings[coordinate] = st.number_input(coordinate, value=0.0, format="%.6g")
    return lambda: conus_point(backend, numerics["n_er"], numerics["n_enu"], couplings)


def _solar_form(context, detector):
    analysis = st.selectbox("Analysis", SOLAR_ANALYSES)
    if analysis == "Multibin SM (nuclear response)":
        if detector == "PandaX-4T":
            st.caption("US2 nominal Qy mean map, eight Ne bins. The full event-level response remains unavailable.")
        else:
            st.caption("Three ordered response bins for each of SR0 and SR1.")
    elif analysis == "Multibin light vector (KN)":
        st.caption("Existing light-vector benchmark with Klein–Nystrand form factor.")
    sample = st.selectbox("Single-bin sample", SOLAR_SAMPLES[detector]) if analysis.startswith("Single-bin") else None
    tail = "bounded"
    if sample == "XENONnT":
        tail = st.selectbox("Acceptance beyond the verified endpoint", ("bounded", "flat_sensitivity"))
    propagation, composition = "nsi_msw", "gs98"
    epsilons, vector, backend = None, {}, "slow"
    if analysis == "Single-bin electron NSI":
        propagation = st.selectbox("Solar propagation", ("nsi_msw", "sm_fixed"))
        composition = st.selectbox("Solar composition", ("gs98", "agss09"))
        backend = st.radio("Backend", ("slow", "fast"), horizontal=True, key="solar_backend")
        a, b = st.columns(2)
        epsilons = (a.number_input("εee uV", value=0.0, format="%.6g"),
                    b.number_input("εee dV", value=0.0, format="%.6g"))
    elif analysis == "Multibin light vector (KN)":
        vector = {
            "mass_MeV": st.number_input("Mediator mass [MeV]", min_value=1e-6, value=10.0),
            "coupling": st.number_input("Vector coupling", min_value=0.0, value=2e-5, format="%.6g"),
            "scenario": st.selectbox("Vector charges", ("universal", "b_minus_l")),
        }
    numerics = _grid(41, 32)

    def run():
        experiment = prepare_solar(context, detector, analysis, sample=sample, tail=tail,
                                   propagation=propagation, composition=composition, vector=vector)
        result = solar_point(experiment, numerics, backend=backend, epsilons=epsilons)
        result["metadata"].update(
            analysis=analysis, sample=sample, tail=tail if sample else None,
            propagation=propagation if epsilons is not None else None,
            composition=composition if epsilons is not None else None,
            vector=vector or None,
        )
        return result
    return run


def render_page(context):
    context.render_page_header(PAGE_TITLE, PAGE_DESCRIPTION)
    detector = st.selectbox("Experiment", ("CONUS+", *SOLAR_SAMPLES))
    run = _conus_form() if detector == "CONUS+" else _solar_form(context, detector)
    if st.button("Calculate prediction", type="primary"):
        try:
            with st.spinner(f"Calculating {detector}"):
                st.session_state[f"other_result_{detector}"] = run()
        except (ValueError, TypeError, KeyError, OSError, RuntimeError) as error:
            st.error(str(error))

    result = st.session_state.get(f"other_result_{detector}")
    if result is None:
        return
    frame = pd.DataFrame(result["rows"])
    metadata = result["metadata"]
    if "profile_chi2" in metadata:
        events, fit = st.columns(2)
        events.metric("Predicted events", f"{frame['events'].sum():.6g}")
        fit.metric("Profile χ²", f"{metadata['profile_chi2']:.6g}")
    elif metadata.get("coverage_complete") is False:
        lo, hi = metadata["full_signal_bounds"]
        st.metric("Predicted signal bounds [events]", f"{lo:.6g} to {hi:.6g}")
        st.info("The full fitted-signal χ² requires an explicit efficiency assumption beyond the verified endpoint.")
    else:
        st.metric("Predicted events", f"{frame['events'].sum():.6g}")
    fig, axis = plt.subplots()
    axis.stairs(frame["events"], [*frame["left"], frame["right"].iloc[-1]])
    axis.set(xlabel=metadata["axis"], ylabel="Predicted events per bin")
    st.pyplot(fig)
    plot = png_bytes(fig)
    plt.close(fig)
    st.dataframe(frame, hide_index=True)
    files = {"prediction.csv": csv_bytes(frame), "run.json": json_text(metadata), "prediction.png": plot}
    if result.get("components"):
        parts = pd.DataFrame(result["components"])
        with st.expander("Run and isotope components"):
            st.dataframe(parts, hide_index=True)
        files["components.csv"] = csv_bytes(parts)
    with st.expander("Model, grid and evidence"):
        st.json(metadata)
    st.download_button("Download prediction CSV", files["prediction.csv"], "prediction.csv")
    if st.button("Save run files"):
        try:
            path = save_bundle(context.output_dir / "other_experiments", metadata["dataset"], files)
            st.success(str(path))
        except OSError as error:
            st.error(str(error))

