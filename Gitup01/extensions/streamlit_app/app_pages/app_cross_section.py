from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Mapping, Sequence

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import streamlit as st

from analysis.kernels.basis import li2026_left_basis_current
from common.foundation.paths import responses_path as default_responses_path
from physics.nuclear.response import ResponseDB
from physics.rates.differential import differential_cross_section_nn
from physics.sources.state import pure_flavor_state
from ..adapters.wilson import C10_MODES, parse_coefficients, wilson_matrices
from ..adapters.kernels import fresh_directory


PAGE_TITLE = "Cross section calculation"
PAGE_DESCRIPTION = "Differential CEvNS cross-section curves from Gitup01."
PAGE_GROUP = "Direct Physics"
PAGE_ORDER = 10
NAV_LABEL = "Cross section"

Triplet = tuple[int, int, str]
_PAGE_PREFIX = "xsec"


@dataclass(frozen=True)
class CurveRecipe:
    label: str
    weights: dict[str, float]


def _k(name: str) -> str:
    return f"{_PAGE_PREFIX}_{name}"


def _jsonify(obj: Any) -> Any:
    if isinstance(obj, Path):
        return str(obj)
    if isinstance(obj, np.ndarray):
        return obj.tolist()
    if isinstance(obj, np.generic):
        return obj.item()
    if isinstance(obj, complex):
        return {"real": float(obj.real), "imag": float(obj.imag)}
    if isinstance(obj, Mapping):
        return {str(k): _jsonify(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_jsonify(v) for v in obj]
    return obj


def _write_json(path: Path, obj: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(_jsonify(obj), indent=2, ensure_ascii=False), encoding="utf-8")


def _ensure_output_run_dir(base_dir: Path) -> Path:
    out = fresh_directory(base_dir / "cross_section", "curves")
    out.mkdir()
    return out


def _load_response_db(path: str) -> ResponseDB:
    return ResponseDB(path)


@st.cache_data(show_spinner=False)
def _basis_rows() -> list[dict[str, Any]]:
    rows = []
    for item in li2026_left_basis_current():
        rows.append(
            {
                "index": int(item.index),
                "name": str(item.name),
                "label": str(item.label),
                "triplet": tuple(item.triplet),
            }
        )
    return rows


def _format_triplet(triplet: Sequence[Any]) -> str:
    dim, idx, quark = int(triplet[0]), int(triplet[1]), str(triplet[2] or "")
    return f"C({dim},{idx})" + (f"_{quark}" if quark else "")


def _basis_dataframe() -> pd.DataFrame:
    rows = []
    for row in _basis_rows():
        triplet = tuple(row["triplet"])
        rows.append(
            {
                "index": int(row["index"]),
                "name": str(row["name"]),
                "label": str(row["label"]),
                "triplet": _format_triplet(triplet),
                "dim": int(triplet[0]),
                "operator_index": int(triplet[1]),
                "quark": str(triplet[2] or ""),
            }
        )
    return pd.DataFrame(rows)


def _basis_catalogue() -> dict[str, Triplet]:
    out: dict[str, Triplet] = {}
    for row in _basis_rows():
        triplet = tuple(row["triplet"])
        out[str(row["label"])] = triplet
        out[f"C({triplet[0]},{triplet[1]})" + (f"_{triplet[2]}" if triplet[2] else "")] = triplet
    return out


def _parse_curve_expression(expr: str, targets: Sequence[str]) -> dict[str, float]:
    allowed = set(targets)
    weights: dict[str, float] = {}
    for part in str(expr).split("+"):
        item = part.strip()
        if not item:
            continue
        if "*" in item:
            coef, target = item.split("*", 1)
            weight = float(coef.strip())
            name = target.strip()
        else:
            weight = 1.0
            name = item
        if name not in allowed:
            raise ValueError(f"Unknown target {name!r} in curve expression")
        weights[name] = weights.get(name, 0.0) + weight
    if not weights:
        raise ValueError("Curve expression is empty")
    return weights


def _parse_curve_recipes(text: str, targets: Sequence[str]) -> list[CurveRecipe]:
    recipes: list[CurveRecipe] = []
    for lineno, raw in enumerate(str(text).splitlines(), start=1):
        line = raw.split("#", 1)[0].strip()
        if not line:
            continue
        if "=" not in line:
            raise ValueError(f"Line {lineno}: expected 'label = expression'")
        label, expr = line.split("=", 1)
        label = label.strip()
        if not label:
            raise ValueError(f"Line {lineno}: empty curve label")
        recipes.append(CurveRecipe(label=label, weights=_parse_curve_expression(expr, targets)))
    return recipes


def _sample_recipes(targets: Sequence[str], weights: Mapping[str, float]) -> str:
    lines = [f"{target} = {target}" for target in targets]
    if len(targets) > 1:
        expr = " + ".join(f"{float(weights.get(t, 1.0)):g}*{t}" for t in targets)
        lines.append(f"Mixture = {expr}")
    return "\n".join(lines)


def _weighted_average(curves: Mapping[str, np.ndarray], weights: Mapping[str, float]) -> np.ndarray:
    total_weight = float(sum(weights.values()))
    if total_weight == 0.0:
        raise ValueError("Curve recipe has zero total weight")
    first = np.zeros_like(next(iter(curves.values())), dtype=float)
    for target, weight in weights.items():
        first = first + float(weight) * np.asarray(curves[target], dtype=float)
    return first / total_weight


def _compute_target_curve(
    db: ResponseDB,
    target: str,
    x_values: np.ndarray,
    *,
    plot_mode: str,
    fixed_recoil_keV: float,
    fixed_enu_mev: float,
    wc_triplets: Mapping[Triplet, complex],
    include_sm: bool,
    sin2thetaW: float,
    c10_mass_mode: str,
    flavor_mode: str,
) -> np.ndarray:
    resp = db.get(target)
    rho = pure_flavor_state("e")
    matrices = wilson_matrices(wc_triplets, flavor_mode)
    if plot_mode == "enu":
        return np.asarray(
            differential_cross_section_nn(
                resp,
                ER_keV=float(fixed_recoil_keV),
                Enu_MeV=x_values,
                rho=rho,
                wc_triplets=matrices,
                include_sm=include_sm,
                sin2thetaW=float(sin2thetaW),
                c10_mass_mode=C10_MODES[c10_mass_mode],
            ).dsigma_cm2_per_keV,
            dtype=float,
        )
    vals = []
    for er in x_values:
        vals.append(
            float(
                differential_cross_section_nn(
                    resp,
                    ER_keV=float(er),
                    Enu_MeV=float(fixed_enu_mev),
                    rho=rho,
                    wc_triplets=matrices,
                    include_sm=include_sm,
                    sin2thetaW=float(sin2thetaW),
                    c10_mass_mode=C10_MODES[c10_mass_mode],
                ).dsigma_cm2_per_keV
            )
        )
    return np.asarray(vals, dtype=float)


def _build_run(
    *,
    db: ResponseDB,
    selected_targets: Sequence[str],
    recipes: Sequence[CurveRecipe],
    x_values: np.ndarray,
    plot_mode: str,
    fixed_recoil_keV: float,
    fixed_enu_mev: float,
    wc_triplets: Mapping[Triplet, complex],
    include_sm: bool,
    add_sm_reference: bool,
    sin2thetaW: float,
    c10_mass_mode: str,
    flavor_mode: str,
) -> dict[str, Any]:
    target_np: dict[str, np.ndarray] = {}
    target_sm: dict[str, np.ndarray] = {}
    for target in selected_targets:
        target_np[target] = _compute_target_curve(
            db,
            target,
            x_values,
            plot_mode=plot_mode,
            fixed_recoil_keV=fixed_recoil_keV,
            fixed_enu_mev=fixed_enu_mev,
            wc_triplets=wc_triplets,
            include_sm=include_sm,
            sin2thetaW=sin2thetaW,
            c10_mass_mode=c10_mass_mode,
            flavor_mode=flavor_mode,
        )
        if add_sm_reference:
            target_sm[target] = _compute_target_curve(
                db,
                target,
                x_values,
                plot_mode=plot_mode,
                fixed_recoil_keV=fixed_recoil_keV,
                fixed_enu_mev=fixed_enu_mev,
                wc_triplets={},
                include_sm=True,
                sin2thetaW=sin2thetaW,
                c10_mass_mode=c10_mass_mode,
                flavor_mode=flavor_mode,
            )

    curves: dict[str, np.ndarray] = {}
    for recipe in recipes:
        curves[recipe.label] = _weighted_average(target_np, recipe.weights)
        if add_sm_reference:
            curves[f"{recipe.label} [SM]"] = _weighted_average(target_sm, recipe.weights)

    if plot_mode == "enu":
        x_label = "Neutrino energy E_nu [MeV]"
        title = f"Differential cross section at T = {fixed_recoil_keV:g} keV"
    else:
        x_label = "Nuclear recoil T [keV]"
        title = f"Differential cross section at E_nu = {fixed_enu_mev:g} MeV"
    return {
        "timestamp": datetime.now().isoformat(timespec="seconds"),
        "x_values": x_values,
        "curves": curves,
        "x_label": x_label,
        "y_label": "d sigma / dT [cm^2 / keV]",
        "title": title,
    }


def _full_dataframe(run: Mapping[str, Any], labels: Sequence[str] | None = None) -> pd.DataFrame:
    labels = list(labels or run["curves"].keys())
    data: dict[str, Any] = {"x": np.asarray(run["x_values"], dtype=float)}
    for label in labels:
        data[label] = np.asarray(run["curves"][label], dtype=float)
    return pd.DataFrame(data)


def _preview_dataframe(run: Mapping[str, Any], labels: Sequence[str], n_rows: int = 12) -> pd.DataFrame:
    df = _full_dataframe(run, labels)
    if len(df) <= n_rows:
        return df
    indices = np.linspace(0, len(df) - 1, n_rows).round().astype(int)
    return df.iloc[indices].reset_index(drop=True)


def _plot_figure(run: Mapping[str, Any], labels: Sequence[str], *, log_y: bool) -> Any:
    fig, ax = plt.subplots(figsize=(9.0, 5.6), dpi=150)
    for label in labels:
        ax.plot(np.asarray(run["x_values"], dtype=float), np.asarray(run["curves"][label], dtype=float), label=label)
    ax.set_xlabel(str(run["x_label"]))
    ax.set_ylabel(str(run["y_label"]))
    ax.set_title(str(run["title"]))
    if log_y:
        ax.set_yscale("log")
    ax.grid(True, alpha=0.25)
    ax.legend(frameon=False, fontsize=9)
    fig.tight_layout()
    return fig


def _save_artifacts(out_dir: Path, run: Mapping[str, Any], config: Mapping[str, Any]) -> dict[str, str]:
    full_csv = out_dir / "cross_section_full.csv"
    config_json = out_dir / "cross_section_config.json"
    summary_json = out_dir / "cross_section_summary.json"
    _full_dataframe(run).to_csv(full_csv, index=False)
    _write_json(config_json, config)
    _write_json(
        summary_json,
        {
            "timestamp": run["timestamp"],
            "curve_count": len(run["curves"]),
            "x_min": float(np.min(run["x_values"])),
            "x_max": float(np.max(run["x_values"])),
            "outputs": {"full_csv": full_csv, "config_json": config_json},
        },
    )
    return {"full_csv": str(full_csv), "config_json": str(config_json), "summary_json": str(summary_json)}


def _context_path(context: Any, name: str, fallback: Path) -> Path:
    value = getattr(context, name, None)
    return Path(value) if value is not None else fallback


def _render_header(context: Any, title: str, subtitle: str, badges: Sequence[str], status: str) -> None:
    fn = getattr(context, "render_page_header", None)
    if callable(fn):
        fn(title, subtitle, badges=badges, status=status)
    else:
        st.title(title)
        st.caption(subtitle)


def _render_metrics(context: Any, items: Sequence[tuple[str, str, str]]) -> None:
    fn = getattr(context, "render_metric_cards", None)
    if callable(fn):
        fn(items)
    else:
        cols = st.columns(len(items), gap="small")
        for col, (label, value, sub) in zip(cols, items):
            with col:
                st.metric(label, value, help=sub)


def render_page(context=None) -> None:
    base_dir = _context_path(context, "base_dir", Path(__file__).resolve().parent)
    responses_path = _context_path(context, "responses_path", default_responses_path())
    output_root = _context_path(context, "output_dir", base_dir / "app_outputs")

    response_ok = responses_path.is_file()
    db = None
    load_error = ""
    if response_ok:
        try:
            db = _load_response_db(str(responses_path))
        except Exception as exc:
            load_error = str(exc)

    basis_rows = _basis_rows()
    catalogue = _basis_catalogue()
    available_targets = db.nuclei() if db is not None else []

    _render_header(
        context,
        "Cross section",
        "Differential CEvNS cross-section curves with cached runs and exportable tables.",
        badges=["Direct Physics", "ResponseDB", responses_path.name],
        status="Live calculation",
    )
    _render_metrics(
        context,
        [
            ("Response file", "Found" if response_ok else "Missing", responses_path.name),
            ("Available targets", str(len(available_targets)), "loaded from responses_all.json"),
            ("Operator labels", str(len(basis_rows)), "CEvNS-pyEFT LEFT basis"),
            ("Output directory", "app_outputs", "created under CEvNS-pyEFT"),
        ],
    )

    if not response_ok:
        st.error("Set a valid responses_all.json path in the app sidebar before generating plots.")
        st.code(str(responses_path), language=None)
        return
    if db is None:
        st.error(f"Failed to load response database: {load_error}")
        return

    left, right = st.columns([1.0, 1.7], gap="large")
    with left:
        with st.expander("Step 1. Inputs", expanded=True):
            st.caption(f"Response file: {responses_path.name}")
            default_targets = ["Cs133"] if "Cs133" in available_targets else available_targets[:1]
            selected_targets = st.multiselect(
                "Target nucleus / nuclei",
                options=available_targets,
                default=default_targets,
                help="Choose one or more nuclei for the curve recipes.",
            )
            weights: dict[str, float] = {}
            with st.expander("Default mixture weights", expanded=False):
                for target in selected_targets:
                    weights[target] = float(st.number_input(f"Default weight: {target}", min_value=0.0, value=1.0, step=0.1, format="%.6f"))
            mode_label = st.radio(
                "Plot mode",
                [
                    "Cross section vs neutrino energy (fixed recoil)",
                    "Cross section vs recoil energy (fixed neutrino energy)",
                ],
            )
            plot_mode = "enu" if mode_label.startswith("Cross section vs neutrino") else "recoil"

        with st.expander("Step 2. EFT setup", expanded=True):
            c1, c2 = st.columns(2)
            with c1:
                sin2thetaW = float(st.number_input("sin^2(theta_W)", value=0.2387, step=0.0001, format="%.4f"))
            with c2:
                c10_mass_mode = st.selectbox("c10 mass mode", ["paper", "flavor"], index=0)
                flavor_mode = st.selectbox("Wilson flavor (initial->final for transitions)", ("e", "e->mu", "e->tau"))
            wc_text = st.text_area("Wilson coefficients", value="C(6,1)_u = 0.0", height=110)
            include_sm = st.checkbox("Default: include Standard Model contribution", value=True)
            add_sm_reference = st.checkbox("Also compute a pure SM reference curve", value=True)
            sample = _sample_recipes(selected_targets, weights) if selected_targets else ""
            if st.button("Load sample curve recipes", width="stretch", disabled=not selected_targets):
                st.session_state[_k("recipes_text")] = sample
            recipes_text = st.text_area(
                "Curve recipes",
                value=st.session_state.get(_k("recipes_text"), sample),
                height=135,
                disabled=not selected_targets,
            )
            with st.expander("Available operator labels", expanded=False):
                st.dataframe(_basis_dataframe(), width="stretch", hide_index=True)

        with st.expander("Step 3. Kinematics", expanded=True):
            c1, c2 = st.columns(2)
            with c1:
                fixed_recoil_keV = float(st.number_input("Fixed recoil T [keV]", value=5.0, min_value=0.0, step=0.5))
            with c2:
                fixed_enu_mev = float(st.number_input("Fixed neutrino energy E_nu [MeV]", value=30.0, min_value=0.0, step=1.0))
            defaults = (0.1, 60.0) if plot_mode == "enu" else (0.1, 40.0)
            c1, c2 = st.columns(2)
            with c1:
                x_min = float(st.number_input("x-axis minimum", value=float(defaults[0]), format="%.6g"))
            with c2:
                x_max = float(st.number_input("x-axis maximum", value=float(defaults[1]), format="%.6g"))
            n_grid = int(st.slider("Number of grid points", min_value=25, max_value=1000, value=250, step=25))
            log_y = st.checkbox("Use logarithmic y-axis", value=True)

        generate = st.button("Generate cross-section plot", disabled=not selected_targets, width="stretch", type="primary")

    with right:
        with st.container(border=True):
            st.markdown("<div class='section-kicker'>Key formula</div>", unsafe_allow_html=True)
            st.markdown("**Differential cross section**")
            st.latex(r"\frac{d\sigma}{dT_{nr}} = \frac{m_A}{8\pi E_\nu^2}\overline{|\mathcal{M}|^2}")
            st.caption("This page evaluates the theory-level CEvNS differential cross section before flux folding and detector response.")
        st.markdown("<div style='height:0.75rem'></div>", unsafe_allow_html=True)

        progress_slot = st.empty()
        if generate:
            try:
                if x_max <= x_min:
                    raise ValueError("x-axis maximum must be larger than x-axis minimum")
                wc_triplets = parse_coefficients(wc_text, catalogue)
                recipes = _parse_curve_recipes(recipes_text, selected_targets)
                x_values = np.linspace(float(x_min), float(x_max), int(n_grid), dtype=float)
                out_dir = _ensure_output_run_dir(output_root)
                with st.spinner("Computing cross-section curves..."):
                    run = _build_run(
                        db=db,
                        selected_targets=selected_targets,
                        recipes=recipes,
                        x_values=x_values,
                        plot_mode=plot_mode,
                        fixed_recoil_keV=fixed_recoil_keV,
                        fixed_enu_mev=fixed_enu_mev,
                        wc_triplets=wc_triplets,
                        include_sm=include_sm,
                        add_sm_reference=add_sm_reference,
                        sin2thetaW=sin2thetaW,
                        c10_mass_mode=c10_mass_mode,
                        flavor_mode=flavor_mode,
                    )
                config = {
                    "responses_path": responses_path,
                    "responses_sha256": hashlib.sha256(responses_path.read_bytes()).hexdigest(),
                    "targets": selected_targets,
                    "plot_mode": plot_mode,
                    "fixed_recoil_keV": fixed_recoil_keV,
                    "fixed_enu_mev": fixed_enu_mev,
                    "include_sm": include_sm,
                    "add_sm_reference": add_sm_reference,
                    "sin2thetaW": sin2thetaW,
                    "c10_mass_mode": c10_mass_mode,
                    "wilson_flavor": flavor_mode,
                    "wc_triplets": wc_triplets,
                    "recipes": [recipe.__dict__ for recipe in recipes],
                }
                outputs = _save_artifacts(out_dir, run, config)
                run["config"] = config
                run["outputs"] = outputs
                run["output_dir"] = str(out_dir)
                st.session_state[_k("cached_run")] = run
                st.session_state[_k("visible_labels")] = list(run["curves"].keys())
                st.success("Cross-section run generated.")
            except Exception as exc:
                progress_slot.error(str(exc))

        cached = st.session_state.get(_k("cached_run"))
        with st.container(border=True):
            st.markdown("#### Result panel")
            tabs = st.tabs(["Plot", "Style", "Preview table", "Export", "Metadata"])
            if not cached:
                with tabs[0]:
                    st.info("Choose the settings on the left and click Generate cross-section plot.")
                with tabs[1]:
                    st.info("Curve style controls appear after a run is generated.")
                with tabs[2]:
                    st.info("A preview table appears after a run is generated.")
                with tabs[3]:
                    st.info("CSV export appears after a run is generated.")
                with tabs[4]:
                    st.json({"base_dir": str(base_dir), "responses_path": str(responses_path), "response_file_ok": response_ok}, expanded=False)
                return

            labels_all = list(cached["curves"].keys())
            visible_labels = st.session_state.get(_k("visible_labels"), labels_all)
            visible_labels = [label for label in visible_labels if label in labels_all] or labels_all

            with tabs[0]:
                m1, m2, m3, m4 = st.columns(4)
                m1.metric("Selected targets", len(cached["config"]["targets"]))
                m2.metric("Recipe count", len(cached["config"]["recipes"]))
                m3.metric("Active WC entries", len(cached["config"]["wc_triplets"]))
                m4.metric("Cached curves", len(labels_all))
                st.caption(f"Cached output folder: {cached.get('output_dir', '')}")
                if visible_labels:
                    fig = _plot_figure(cached, visible_labels, log_y=bool(st.session_state.get(_k("log_y"), log_y)))
                    st.pyplot(fig, clear_figure=True, width="stretch")
                else:
                    st.info("No curves are currently selected.")

            with tabs[1]:
                st.caption("Display controls update the cached plot only; they do not rerun the physics calculation.")
                selected = st.multiselect("Visible curves", labels_all, default=visible_labels)
                st.session_state[_k("visible_labels")] = selected
                st.session_state[_k("log_y")] = st.checkbox("Logarithmic y-axis", value=bool(st.session_state.get(_k("log_y"), log_y)))
                st.success("Display state updated. Open the Plot tab to view it.")

            with tabs[2]:
                if visible_labels:
                    st.dataframe(_preview_dataframe(cached, visible_labels), width="stretch", hide_index=True)
                else:
                    st.info("No curves are currently selected for table preview.")

            with tabs[3]:
                full_df = _full_dataframe(cached)
                visible_df = _full_dataframe(cached, visible_labels) if visible_labels else pd.DataFrame()
                st.download_button("Download full cached run CSV", full_df.to_csv(index=False).encode("utf-8"), "cross_section_full.csv", "text/csv")
                if not visible_df.empty:
                    st.download_button("Download visible curves CSV", visible_df.to_csv(index=False).encode("utf-8"), "cross_section_visible.csv", "text/csv")
                    st.dataframe(visible_df, width="stretch", hide_index=True, height=320)

            with tabs[4]:
                st.json(
                    {
                        "timestamp": cached.get("timestamp"),
                        "output_dir": cached.get("output_dir"),
                        "responses_path": str(responses_path),
                        "x_label": cached.get("x_label"),
                        "y_label": cached.get("y_label"),
                        "config": cached.get("config"),
                        "outputs": cached.get("outputs"),
                    },
                    expanded=False,
                )

