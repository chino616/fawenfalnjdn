from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, replace
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Mapping, Sequence

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import streamlit as st

from analysis.kernels.basis import li2026_left_basis_current
from common.contracts.parameters import IntegrationSettings, TheoryPoint
from common.contracts.target import TargetIsotope
from common.foundation.constants import AMU_GEV
from common.foundation.paths import responses_path as default_responses_path
from experiments.loader import load_experiment
from physics.nuclear.response import ResponseDB
from physics.rates.recoil import integrate_recoil_yield
from physics.sources.sns import LEGACY_COMPONENT_IDS
from physics.targets.recipes import LEGACY_ATOMIC_MASS_KG
from physics.theory.li2026.adapter import Li2026LegacyInteraction
from ..adapters.wilson import C10_MODES, parse_coefficients, wilson_matrices
from ..adapters.kernels import fresh_directory


PAGE_TITLE = "Differential event number"
PAGE_DESCRIPTION = "Flux-folded recoil-spectrum curves from Gitup01."
PAGE_GROUP = "Direct Physics"
PAGE_ORDER = 20
NAV_LABEL = "Differential event rate"

Triplet = tuple[int, int, str]
_PAGE_PREFIX = "event"

DATASETS = ("CsI2021", "CsI2017", "Ar2020")
FLAVORS = ("e", "mu", "mub")
DATASET_THRESHOLDS_KEV = {"CsI2021": 0.0, "CsI2017": 4.9 / 1.17, "Ar2020": 20.0}


@dataclass(frozen=True)
class CurveRecipe:
    label: str
    weights: dict[str, float]


@dataclass(frozen=True)
class ParsedCustomCurve:
    label: str
    x: np.ndarray
    y: np.ndarray
    color: str | None = None
    linestyle: str = "--"
    linewidth: float = 2.0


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
    out = fresh_directory(base_dir / "differential_event", "spectrum")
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


def _dataset_targets(dataset: str, available_targets: Sequence[str]) -> list[str]:
    preferred = {
        "CsI2021": ["Cs133", "I127"],
        "CsI2017": ["Cs133", "I127"],
        "Ar2020": ["Ar40"],
    }.get(dataset, [])
    return [target for target in preferred if target in available_targets] or list(available_targets[:1])


def _dataset_weights(dataset: str, selected_targets: Sequence[str]) -> dict[str, float]:
    if dataset in {"CsI2021", "CsI2017"}:
        return {target: (133.0 if target == "Cs133" else 127.0 if target == "I127" else 1.0) for target in selected_targets}
    return {target: 1.0 for target in selected_targets}


def _detector_note(dataset: str) -> str:
    if dataset in {"CsI2021", "CsI2017"}:
        return "CsI targets are combined with 133:127 stoichiometric weights unless edited."
    if dataset == "Ar2020":
        return "Ar2020 uses the Ar40 target and SNS flux normalization from the local engine."
    return "Dataset-specific detector assumptions are taken from the local engine."


def _rate_per_kg(
    target: TargetIsotope,
    component,
    interaction,
    er_grid: np.ndarray,
    *,
    point: TheoryPoint,
    n_enu: int,
) -> np.ndarray:
    numerics = IntegrationSettings(n_enu=n_enu)
    result = integrate_recoil_yield(
        component, target, interaction, parameters=point, numerics=numerics, recoil_keV=er_grid,
    )
    return result.values_per_keV / target.nucleus_mass_kg


def _weighted_average(curves: Mapping[str, np.ndarray], weights: Mapping[str, float]) -> np.ndarray:
    total_weight = float(sum(weights.values()))
    if total_weight == 0.0:
        raise ValueError("Curve recipe has zero total weight")
    out = np.zeros_like(next(iter(curves.values())), dtype=float)
    for target, weight in weights.items():
        out = out + float(weight) * np.asarray(curves[target], dtype=float)
    return out / total_weight


def _compute_run(
    *,
    db: ResponseDB,
    experiment,
    dataset: str,
    selected_targets: Sequence[str],
    recipes: Sequence[CurveRecipe],
    er_grid: np.ndarray,
    flavors: Sequence[str],
    wc_triplets: Mapping[Triplet, complex],
    include_sm: bool,
    add_sm_reference: bool,
    sin2thetaW: float,
    c10_mass_mode: str,
    flavor_mode: str,
    n_enu: int,
    normalization: str,
    progress_callback: Callable[[int, int, str], None] | None = None,
) -> dict[str, Any]:
    model = experiment.model
    detector_mass = model.targets.detector_mass_kg
    fluence = model.source.for_run(model.run)
    parts = {part.component_id: part for part in fluence.components}
    actual_targets = {target.isotope_id: target for target in model.targets.isotopes}
    target_ids = {label: "I127" if label == "I" else label for label in selected_targets}
    custom_keys = {label: label for label, isotope in target_ids.items() if isotope not in actual_targets}
    c10_mode = C10_MODES[c10_mass_mode]
    native_interaction = model.interaction
    if native_interaction.c10_mass_mode != c10_mode:
        native_interaction = replace(native_interaction, c10_mass_mode=c10_mode)
    custom_interaction = (
        Li2026LegacyInteraction(db.path, custom_keys, c10_mode) if custom_keys else None
    )
    point = TheoryPoint(wilson_matrices(wc_triplets, flavor_mode), include_sm, sin2thetaW)
    sm_point = TheoryPoint(include_sm=True, sin2thetaW=sin2thetaW)
    target_flavor: dict[str, dict[str, np.ndarray]] = {flavor: {} for flavor in flavors}
    target_sm: dict[str, dict[str, np.ndarray]] = {flavor: {} for flavor in flavors}
    total_steps = len(selected_targets) * len(flavors) * (2 if add_sm_reference else 1)
    done = 0

    def update(message: str) -> None:
        if progress_callback is not None:
            progress_callback(done, total_steps, message)

    for flavor in flavors:
        for target in selected_targets:
            isotope = actual_targets.get(target_ids[target])
            interaction = native_interaction
            if isotope is None:
                mass_number = int(db.get(target).get_basic("A"))
                isotope = TargetIsotope(target, mass_number * AMU_GEV, mass_number * LEGACY_ATOMIC_MASS_KG, 1)
                interaction = custom_interaction
            component = parts[LEGACY_COMPONENT_IDS[flavor]]
            target_flavor[flavor][target] = _rate_per_kg(
                isotope, component, interaction, er_grid, point=point, n_enu=n_enu,
            )
            done += 1
            if progress_callback is not None:
                progress_callback(done, total_steps, f"Finished {target} {flavor}")
            if add_sm_reference:
                if point.include_sm and not point.wc_triplets:
                    target_sm[flavor][target] = target_flavor[flavor][target]
                else:
                    target_sm[flavor][target] = _rate_per_kg(
                        isotope, component, interaction, er_grid, point=sm_point, n_enu=n_enu,
                    )
                done += 1
                if progress_callback is not None:
                    progress_callback(done, total_steps, f"Finished SM {target} {flavor}")

    curves: dict[str, np.ndarray] = {}
    multiplier = detector_mass if normalization == "Events / detector / keV" else 1.0
    for recipe in recipes:
        total = np.zeros_like(er_grid, dtype=float)
        total_sm = np.zeros_like(er_grid, dtype=float)
        for flavor in flavors:
            flavor_curve = _weighted_average(target_flavor[flavor], recipe.weights) * multiplier
            curves[f"{recipe.label} [{flavor}]"] = flavor_curve
            total = total + flavor_curve
            if add_sm_reference:
                total_sm = total_sm + _weighted_average(target_sm[flavor], recipe.weights) * multiplier
        curves[f"{recipe.label} [total]"] = total
        if add_sm_reference:
            curves[f"{recipe.label} [SM total]"] = total_sm

    y_label = "dN/dE_R [events / detector / keV]" if normalization == "Events / detector / keV" else "dN/dE_R [events / kg / keV]"
    return {
        "timestamp": datetime.now().isoformat(timespec="seconds"),
        "dataset": dataset,
        "er_grid": er_grid,
        "curves": curves,
        "x_label": "Nuclear recoil T [keV]",
        "y_label": y_label,
        "title": f"Li2026 flux-folded differential event rate ({dataset})",
        "normalization": normalization,
    }


def _parse_custom_curve_blocks(text: str) -> list[ParsedCustomCurve]:
    curves: list[ParsedCustomCurve] = []
    current_header: str | None = None
    current_rows: list[tuple[float, float]] = []

    def flush() -> None:
        nonlocal current_header, current_rows
        if current_header is None:
            return
        if current_rows:
            parts = [part.strip() for part in current_header.split("|")]
            label = parts[0] or "Custom reference"
            opts = {"color": None, "linestyle": "--", "linewidth": 2.0}
            for part in parts[1:]:
                if "=" not in part:
                    continue
                key, value = [x.strip() for x in part.split("=", 1)]
                if key == "linewidth":
                    opts[key] = float(value)
                elif key in opts:
                    opts[key] = value
            curves.append(
                ParsedCustomCurve(
                    label=label,
                    x=np.asarray([row[0] for row in current_rows], dtype=float),
                    y=np.asarray([row[1] for row in current_rows], dtype=float),
                    color=opts["color"],
                    linestyle=str(opts["linestyle"]),
                    linewidth=float(opts["linewidth"]),
                )
            )
        current_header = None
        current_rows = []

    for raw in str(text).splitlines():
        line = raw.strip()
        if not line:
            flush()
            continue
        fields = line.replace(",", " ").split()
        if len(fields) >= 2:
            try:
                current_rows.append((float(fields[0]), float(fields[1])))
                continue
            except ValueError:
                pass
        flush()
        current_header = line
    flush()
    return curves


def _full_dataframe(run: Mapping[str, Any], labels: Sequence[str] | None = None) -> pd.DataFrame:
    labels = list(labels or run["curves"].keys())
    data: dict[str, Any] = {"ER_keV": np.asarray(run["er_grid"], dtype=float)}
    for label in labels:
        data[label] = np.asarray(run["curves"][label], dtype=float)
    return pd.DataFrame(data)


def _preview_dataframe(run: Mapping[str, Any], labels: Sequence[str], n_rows: int = 12) -> pd.DataFrame:
    df = _full_dataframe(run, labels)
    if len(df) <= n_rows:
        return df
    indices = np.linspace(0, len(df) - 1, n_rows).round().astype(int)
    return df.iloc[indices].reset_index(drop=True)


def _plot_figure(
    run: Mapping[str, Any],
    labels: Sequence[str],
    *,
    log_y: bool,
    threshold_keV: float,
    show_threshold: bool,
    custom_curves: Sequence[ParsedCustomCurve],
) -> Any:
    fig, ax = plt.subplots(figsize=(9.2, 5.8), dpi=150)
    er = np.asarray(run["er_grid"], dtype=float)
    for label in labels:
        ax.plot(er, np.asarray(run["curves"][label], dtype=float), label=label)
    for custom in custom_curves:
        ax.plot(custom.x, custom.y, label=custom.label, color=custom.color, linestyle=custom.linestyle, linewidth=custom.linewidth)
    if show_threshold and threshold_keV > 0.0:
        ax.axvspan(0.0, float(threshold_keV), color="red", alpha=0.12)
        ax.axvline(float(threshold_keV), color="red", linewidth=1.2, alpha=0.7)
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
    full_csv = out_dir / "differential_event_full.csv"
    config_json = out_dir / "differential_event_config.json"
    summary_json = out_dir / "differential_event_summary.json"
    _full_dataframe(run).to_csv(full_csv, index=False)
    _write_json(config_json, config)
    _write_json(
        summary_json,
        {
            "timestamp": run["timestamp"],
            "dataset": run["dataset"],
            "curve_count": len(run["curves"]),
            "er_min": float(np.min(run["er_grid"])),
            "er_max": float(np.max(run["er_grid"])),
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
        "Differential event rate",
        "Flux-folded recoil-spectrum curves dN/dE_R with cached runs, custom references, and exportable tables.",
        badges=["Direct Physics", responses_path.name],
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
        st.error("Set a valid responses_all.json path in the app sidebar before generating event-rate curves.")
        st.code(str(responses_path), language=None)
        return
    if db is None:
        st.error(f"Failed to load response database: {load_error}")
        return

    left, right = st.columns([1.0, 1.7], gap="large")
    with left:
        with st.container(border=True):
            with st.expander("Step 1. Beam and dataset", expanded=True):
                st.caption(f"Response file: {responses_path}")
                dataset = st.selectbox("Dataset", DATASETS, index=0)
                flux_components = st.multiselect("Single flux components to compute", FLAVORS, default=list(FLAVORS))
                normalization = st.selectbox("Normalization", ["Events / detector / keV", "Events / kg / keV"], index=0)
                with st.expander("Resolved paths from app sidebar", expanded=False):
                    st.code(f"base_dir = {base_dir}", language=None)
                    st.code(f"responses_path = {responses_path}", language=None)
                    st.code(f"output_root = {output_root}", language=None)

        default_targets = _dataset_targets(dataset, available_targets)
        with st.container(border=True):
            with st.expander("Step 2. Target and EFT setup", expanded=True):
                selected_targets = st.multiselect("Target nucleus / nuclei", available_targets, default=default_targets)
                default_weights = _dataset_weights(dataset, selected_targets)
                weights: dict[str, float] = {}
                with st.expander("Default mixture weights", expanded=False):
                    st.caption(_detector_note(dataset))
                    for target in selected_targets:
                        weights[target] = float(
                            st.number_input(
                                f"Default weight: {target}",
                                min_value=0.0,
                                value=float(default_weights.get(target, 1.0)),
                                step=0.1,
                                format="%.6f",
                            )
                        )
                sample = _sample_recipes(selected_targets, weights) if selected_targets else ""
                if st.button("Load sample curve recipes", width="stretch", disabled=not selected_targets):
                    st.session_state[_k("recipes_text")] = sample
                recipes_text = st.text_area(
                    "Curve recipes",
                    value=st.session_state.get(_k("recipes_text"), sample),
                    height=145,
                    disabled=not selected_targets,
                )
                wc_text = st.text_area("Wilson coefficients", value="C(6,1)_u = 0.0", height=120)
                with st.expander("Available operator labels", expanded=False):
                    st.dataframe(_basis_dataframe(), width="stretch", hide_index=True)

        with st.container(border=True):
            with st.expander("Step 3. Spectrum settings", expanded=True):
                include_sm = st.checkbox("Default: include Standard Model contribution", value=True)
                add_sm_reference = st.checkbox("Also compute a pure SM reference curve", value=True)
                c1, c2 = st.columns(2)
                with c1:
                    sin2thetaW = float(st.number_input("sin^2(theta_W)", value=0.2387, step=0.0001, format="%.4f"))
                with c2:
                    c10_mass_mode = st.selectbox("c10 mass mode", ["paper", "flavor"], index=0)
                    flavor_mode = st.selectbox("Wilson flavor (initial->final for transitions)", ("all", "e", "mu", "e->mu", "e->tau", "mu->e"))
                c1, c2 = st.columns(2)
                with c1:
                    er_min = float(st.number_input("Recoil minimum [keV]", min_value=0.0, value=0.1, step=0.1))
                with c2:
                    er_max_default = 120.0 if dataset == "Ar2020" else 60.0
                    er_max = float(st.number_input("Recoil maximum [keV]", min_value=0.1, value=er_max_default, step=1.0))
                n_er = int(st.slider("Number of recoil grid points", min_value=20, max_value=500, value=40, step=20))
                n_enu = int(st.slider("Number of neutrino-energy integration points", min_value=60, max_value=1200, value=60, step=60))
                log_y = st.checkbox("Use logarithmic y-axis", value=True)
                show_threshold = st.checkbox("Highlight dataset analysis threshold region", value=True)

        generate = st.button("Generate differential event-rate plot", disabled=not selected_targets or not flux_components, width="stretch", type="primary")

    with right:
        with st.container(border=True):
            st.markdown("<div class='section-kicker'>Key formula</div>", unsafe_allow_html=True)
            st.markdown("**Flux-folded recoil spectrum**")
            st.latex(r"\frac{dN}{dE_R} = N_T \int dE_\nu\, \Phi(E_\nu)\frac{d\sigma}{dE_R}")
            st.caption("This page folds the local CEvNS-pyEFT cross-section kernel with SNS flux components.")
        st.markdown("<div style='height:0.5rem'></div>", unsafe_allow_html=True)
        progress_slot = st.empty()

        if generate:
            try:
                if er_max <= er_min:
                    raise ValueError("Recoil maximum must be larger than recoil minimum")
                wc_triplets = parse_coefficients(wc_text, catalogue)
                recipes = _parse_curve_recipes(recipes_text, selected_targets)
                er_grid = np.linspace(float(er_min), float(er_max), int(n_er), dtype=float)
                data_dir = Path(getattr(context, "data_dir", base_dir / "data"))
                experiment = load_experiment(dataset, resources=data_dir.parent)
                out_dir = _ensure_output_run_dir(output_root)
                progress_bar = progress_slot.progress(0.0, text="Preparing computation...")

                def cb(done: int, total: int, message: str) -> None:
                    denom = max(1, int(total))
                    progress_bar.progress(min(1.0, float(done) / denom), text=message)

                run = _compute_run(
                    db=db,
                    experiment=experiment,
                    dataset=dataset,
                    selected_targets=selected_targets,
                    recipes=recipes,
                    er_grid=er_grid,
                    flavors=flux_components,
                    wc_triplets=wc_triplets,
                    include_sm=include_sm,
                    add_sm_reference=add_sm_reference,
                    sin2thetaW=sin2thetaW,
                    c10_mass_mode=c10_mass_mode,
                    flavor_mode=flavor_mode,
                    n_enu=n_enu,
                    normalization=normalization,
                    progress_callback=cb,
                )
                progress_bar.progress(1.0, text="Computation finished.")
                config = {
                    "responses_path": responses_path,
                    "responses_sha256": hashlib.sha256(responses_path.read_bytes()).hexdigest(),
                    "dataset": dataset,
                    "analysis_revision": experiment.definition.analysis_revision,
                    "physics_fingerprint": experiment.physics_fingerprint,
                    "targets": selected_targets,
                    "flux_components": flux_components,
                    "normalization": normalization,
                    "include_sm": include_sm,
                    "add_sm_reference": add_sm_reference,
                    "sin2thetaW": sin2thetaW,
                    "c10_mass_mode": c10_mass_mode,
                    "wilson_flavor": flavor_mode,
                    "wc_triplets": wc_triplets,
                    "recipes": [recipe.__dict__ for recipe in recipes],
                    "n_er": n_er,
                    "n_enu": n_enu,
                }
                outputs = _save_artifacts(out_dir, run, config)
                run["config"] = config
                run["outputs"] = outputs
                run["output_dir"] = str(out_dir)
                st.session_state[_k("cached_run")] = run
                st.session_state[_k("visible_labels")] = [label for label in run["curves"] if "[total]" in label or "[SM total]" in label] or list(run["curves"])
                st.success("Differential event-rate run generated.")
            except Exception as exc:
                progress_slot.error(str(exc))

        cached = st.session_state.get(_k("cached_run"))
        with st.container(border=True):
            st.markdown("#### Result panel")
            tabs = st.tabs(["Plot", "Style", "Preview table", "Export", "Metadata"])
            if not cached:
                with tabs[0]:
                    st.info("Choose the settings on the left and click Generate differential event-rate plot.")
                with tabs[1]:
                    st.info("Curve visibility, style, and custom reference controls appear after a run is generated.")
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
            custom_text = st.session_state.get(_k("custom_text"), "")
            custom_curves = _parse_custom_curve_blocks(custom_text) if custom_text.strip() else []
            threshold = float(DATASET_THRESHOLDS_KEV.get(str(cached["dataset"]), 0.0))

            with tabs[0]:
                m1, m2, m3, m4, m5 = st.columns(5)
                m1.metric("Dataset", str(cached["dataset"]))
                m2.metric("Flux set", len(cached["config"]["flux_components"]))
                m3.metric("Recipe count", len(cached["config"]["recipes"]))
                m4.metric("Active WC", len(cached["config"]["wc_triplets"]))
                m5.metric("Cached curves", len(labels_all))
                st.caption(f"Cached output folder: {cached.get('output_dir', '')}")
                st.caption(_detector_note(str(cached["dataset"])))
                if threshold > 0.0:
                    st.caption(f"Red threshold marker: {threshold:.4g} keV")
                fig = _plot_figure(
                    cached,
                    visible_labels,
                    log_y=bool(st.session_state.get(_k("log_y"), log_y)),
                    threshold_keV=threshold,
                    show_threshold=bool(st.session_state.get(_k("show_threshold"), show_threshold)),
                    custom_curves=custom_curves,
                )
                st.pyplot(fig, clear_figure=True, width="stretch")

            with tabs[1]:
                st.caption("These controls update the cached plot only; they do not rerun the physics calculation.")
                selected = st.multiselect("Visible curves", labels_all, default=visible_labels)
                st.session_state[_k("visible_labels")] = selected
                st.session_state[_k("log_y")] = st.checkbox("Logarithmic y-axis", value=bool(st.session_state.get(_k("log_y"), log_y)))
                st.session_state[_k("show_threshold")] = st.checkbox("Show threshold band", value=bool(st.session_state.get(_k("show_threshold"), show_threshold)))
                custom_text_new = st.text_area(
                    "Custom reference curves",
                    value=custom_text,
                    height=150,
                    help="Use a header line, then x y pairs. Example: Article curve | color=#000000 | linestyle=-- | linewidth=2.0",
                )
                st.session_state[_k("custom_text")] = custom_text_new
                parsed = _parse_custom_curve_blocks(custom_text_new) if custom_text_new.strip() else []
                if parsed:
                    st.dataframe(pd.DataFrame([{"name": c.label, "points": len(c.x), "color": c.color, "linestyle": c.linestyle, "linewidth": c.linewidth} for c in parsed]), width="stretch", hide_index=True)
                st.success("Display state updated. Open the Plot tab to view it.")

            with tabs[2]:
                st.caption("Preview table uses compact sample rows from the full computed event-rate grid.")
                st.dataframe(_preview_dataframe(cached, visible_labels), width="stretch", hide_index=True)

            with tabs[3]:
                full_df = _full_dataframe(cached)
                visible_df = _full_dataframe(cached, visible_labels) if visible_labels else pd.DataFrame()
                st.download_button("Download full computed table as CSV", full_df.to_csv(index=False).encode("utf-8"), f"differential_event_full_{cached['dataset']}.csv", "text/csv")
                if not visible_df.empty:
                    st.download_button("Download currently displayed computed curves as CSV", visible_df.to_csv(index=False).encode("utf-8"), f"differential_event_display_{cached['dataset']}.csv", "text/csv")
                    st.dataframe(visible_df, width="stretch", hide_index=True, height=360)

            with tabs[4]:
                st.json(
                    {
                        "timestamp": cached.get("timestamp"),
                        "output_dir": cached.get("output_dir"),
                        "responses_path": str(responses_path),
                        "dataset": cached.get("dataset"),
                        "normalization": cached.get("normalization"),
                        "config": cached.get("config"),
                        "outputs": cached.get("outputs"),
                    },
                    expanded=False,
                )

