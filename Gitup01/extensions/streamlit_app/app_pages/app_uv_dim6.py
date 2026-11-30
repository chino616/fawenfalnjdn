from __future__ import annotations

import json
import warnings
from dataclasses import fields, is_dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Mapping, Sequence

import pandas as pd
import streamlit as st

from physics.theory.eft import uv_dim6 as uv
from ..adapters.wilson import FAST_WILSON_HANDOFF


PAGE_TITLE = "UV dim-6 bridge"
PAGE_DESCRIPTION = "Match dim-6 UV mediator parameters into CEvNS-pyEFT-ready LEFT Wilson coefficients."
PAGE_GROUP = "EFT Tools"
PAGE_ORDER = 70
NAV_LABEL = "UV dim-6"

_PAGE_PREFIX = "uv_dim6"

_SAMPLE_S12 = {
    "S12": {
        "M": 5.0e3,
        "DS12ld": 1.0,
    }
}

_SAMPLE_S12_V7 = {
    "S12": {
        "M": 5.0e3,
        "DS12ld": 1.0,
    },
    "V7": {
        "M": 5.0e3,
        "DV7ld": 2.0,
    },
}

_EW_COMPLEX_FIELDS = {"Znu", "ZuL", "ZuR", "ZdL", "ZdR"}


def _k(name: str) -> str:
    return f"{_PAGE_PREFIX}_{name}"


def _format_json(obj: Any) -> str:
    return json.dumps(_jsonify(obj), indent=2, ensure_ascii=False)


def _jsonify(obj: Any) -> Any:
    if isinstance(obj, Path):
        return str(obj)
    if isinstance(obj, complex):
        return {"real": float(obj.real), "imag": float(obj.imag)}
    if is_dataclass(obj):
        return {field.name: _jsonify(getattr(obj, field.name)) for field in fields(obj)}
    if isinstance(obj, Mapping):
        return {str(key): _jsonify(value) for key, value in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_jsonify(value) for value in obj]
    return obj


def _context_path(context: Any, attr: str, default: Path, *, base_dir: Path | None = None) -> Path:
    value = getattr(context, attr, None) if context is not None else None
    path = Path(value) if value is not None else Path(default)
    path = path.expanduser()
    if path.is_absolute():
        return path.resolve()
    root = Path(base_dir).expanduser().resolve() if base_dir is not None else Path.cwd()
    return (root / path).resolve()


def _app_dir(context: Any) -> Path:
    return _context_path(context, "app_dir", Path(__file__).resolve().parent)


def _base_dir(context: Any) -> Path:
    app_dir = _app_dir(context)
    return _context_path(context, "base_dir", app_dir, base_dir=app_dir)


def _output_dir(context: Any, base_dir: Path) -> Path:
    return _context_path(context, "output_dir", base_dir / "app_outputs", base_dir=base_dir)


def _ensure_output_run_dir(output_root: Path) -> Path:
    root = output_root / "uv_dim6"
    root.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    out = root / stamp
    counter = 1
    while out.exists():
        out = root / f"{stamp}_{counter:02d}"
        counter += 1
    out.mkdir(parents=True, exist_ok=False)
    return out


def _write_json(path: Path, obj: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(_format_json(obj), encoding="utf-8")


def _format_complex(value: complex, *, digits: int = 12) -> str:
    z = complex(value)
    if abs(z.imag) <= 1.0e-18:
        return f"{z.real:.{digits}g}"
    if abs(z.real) <= 1.0e-18:
        return f"{z.imag:.{digits}g}j"
    return f"{z.real:.{digits}g}{z.imag:+.{digits}g}j"


def _parse_complex_value(value: Any) -> complex:
    if isinstance(value, Mapping):
        return complex(float(value.get("real", 0.0)), float(value.get("imag", 0.0)))
    if isinstance(value, (int, float, complex)):
        return complex(value)
    raw = str(value).strip().replace(" ", "").replace("I", "j").replace("i", "j")
    return complex(raw)


def _parse_json_object(text: str, *, label: str) -> dict[str, Any]:
    try:
        parsed = json.loads(str(text))
    except json.JSONDecodeError as exc:
        raise ValueError(f"{label} is not valid JSON: {exc}") from exc
    if not isinstance(parsed, dict):
        raise ValueError(f"{label} must be a JSON object.")
    return parsed


def _active_mediator_count(params: Mapping[str, Any]) -> int:
    return sum(1 for value in params.values() if isinstance(value, Mapping))


def _nonzero_count(coeffs: Mapping[str, complex], *, atol: float) -> int:
    return sum(1 for value in coeffs.values() if abs(complex(value)) > atol)


def _format_triplet(triplet: Sequence[Any]) -> str:
    dim, idx, quark = int(triplet[0]), int(triplet[1]), str(triplet[2] or "")
    return f"C({dim},{idx})" + (f"_{quark}" if quark else "")


def _fast_scan_text(wc_triplets: Mapping[uv.Triplet, complex]) -> str:
    lines = []
    for triplet, value in sorted(wc_triplets.items(), key=lambda item: (item[0][0], item[0][1], item[0][2])):
        lines.append(f"{_format_triplet(triplet)} = {_format_complex(value)}")
    return "\n".join(lines)


def _coeff_dataframe(
    coeffs: Mapping[str, complex],
    dimensions: Mapping[str, int],
    *,
    atol: float,
    show_zero: bool,
    stage: str,
) -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    for name, value in coeffs.items():
        z = complex(value)
        if not show_zero and abs(z) <= atol:
            continue
        dim = dimensions.get(name)
        rows.append(
            {
                "stage": stage,
                "operator": str(name),
                "operator_dim": "" if dim is None else int(dim),
                "mass_dim": "" if dim is None else int(4 - int(dim)),
                "value": _format_complex(z),
                "real": float(z.real),
                "imag": float(z.imag),
                "abs": float(abs(z)),
            }
        )
    return pd.DataFrame(rows, columns=["stage", "operator", "operator_dim", "mass_dim", "value", "real", "imag", "abs"])


def _triplet_dataframe(wc_triplets: Mapping[uv.Triplet, complex]) -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    for triplet, value in sorted(wc_triplets.items(), key=lambda item: (item[0][0], item[0][1], item[0][2])):
        dim, idx, quark = triplet
        z = complex(value)
        rows.append(
            {
                "label": _format_triplet(triplet),
                "dim": int(dim),
                "operator_index": int(idx),
                "quark": str(quark or ""),
                "value": _format_complex(z),
                "real": float(z.real),
                "imag": float(z.imag),
                "abs": float(abs(z)),
            }
        )
    return pd.DataFrame(rows, columns=["label", "dim", "operator_index", "quark", "value", "real", "imag", "abs"])


def _all_coefficients_dataframe(result: uv.Dim6UVChainResult, *, atol: float, show_zero: bool) -> pd.DataFrame:
    frames = [
        _coeff_dataframe(result.smeft_hat, uv.SMEFT_DIMENSIONS, atol=atol, show_zero=show_zero, stage="SMEFT_hat(mu_UV)"),
        _coeff_dataframe(result.smeft_tilde, uv.SMEFT_DIMENSIONS, atol=atol, show_zero=show_zero, stage="SMEFT_tilde(mu_EW)"),
        _coeff_dataframe(result.left_at_ew_tilde, uv.LEFT_DIMENSIONS, atol=atol, show_zero=show_zero, stage="LEFT_tilde(mu_EW)"),
        _coeff_dataframe(
            result.left_at_hadronic_tilde,
            uv.LEFT_DIMENSIONS,
            atol=atol,
            show_zero=show_zero,
            stage="LEFT_tilde(mu_had)",
        ),
    ]
    return pd.concat(frames, ignore_index=True)


def _parameter_template_dataframe() -> pd.DataFrame:
    rows = []
    for mediator, spec in uv.dim6_uv_parameter_template().items():
        rows.append(
            {
                "mediator": mediator,
                "outputs": ", ".join(spec.get("outputs", ())),
                "params": ", ".join(spec.get("params", ())),
            }
        )
    return pd.DataFrame(rows)


def _show_dataframe(df: pd.DataFrame, *, height: int | None = None) -> None:
    kwargs = {"hide_index": True, "width": "stretch"}
    fallback_kwargs = {"hide_index": True, "use_container_width": True}
    if height is not None:
        kwargs["height"] = height
        fallback_kwargs["height"] = height
    try:
        st.dataframe(df, **kwargs)
    except TypeError:
        st.dataframe(df, **fallback_kwargs)


def _render_header(context: Any) -> None:
    fn = getattr(context, "render_page_header", None)
    if callable(fn):
        fn(
            PAGE_TITLE,
            "Convert audited dim-6 UV mediator parameters into SMEFT, LEFT, and CEvNS-pyEFT fast-scan Wilson inputs.",
            badges=["UV dim-6", "SMEFT -> LEFT", "Fast-scan handoff"],
            status="Mounted page",
        )
    else:
        st.title(PAGE_TITLE)
        st.caption(PAGE_DESCRIPTION)


def _render_metrics(context: Any, items: Sequence[tuple[str, str, str]]) -> None:
    fn = getattr(context, "render_metric_cards", None)
    if callable(fn):
        fn(items)
    else:
        cols = st.columns(len(items), gap="small")
        for col, (label, value, sub) in zip(cols, items):
            with col:
                st.metric(label, value, help=sub)


def _build_convention(mode: str, custom_text: str) -> uv.Dim6Convention:
    if mode == "Default zeros":
        return uv.Dim6Convention()
    if mode == "Unit benchmark":
        return uv.Dim6Convention.unit_benchmark()
    raw = _parse_json_object(custom_text, label="Dim6Convention JSON")
    allowed = {field.name for field in fields(uv.Dim6Convention)}
    unknown = sorted(set(raw) - allowed)
    if unknown:
        raise ValueError(f"Unknown Dim6Convention fields: {', '.join(unknown)}")
    values = {name: 0.0 + 0.0j for name in allowed}
    values.update({name: _parse_complex_value(value) for name, value in raw.items()})
    return uv.Dim6Convention(**values)


def _build_ew_inputs(values: Mapping[str, Any]) -> uv.EWInputs:
    return uv.EWInputs(
        LambdaEW=float(values["LambdaEW"]),
        MZ=float(values["MZ"]),
        e_charge=float(values["e_charge"]),
        sin2thetaW=float(values["sin2thetaW"]),
        Znu=_parse_complex_value(values["Znu"]),
        ZuL=_parse_complex_value(values["ZuL"]),
        ZuR=_parse_complex_value(values["ZuR"]),
        ZdL=_parse_complex_value(values["ZdL"]),
        ZdR=_parse_complex_value(values["ZdR"]),
    )


def _run_chain(
    *,
    params: Mapping[str, Mapping[str, Any]],
    LambdaNP: float,
    include_bosonic: bool,
    convention: uv.Dim6Convention,
    ew: uv.EWInputs,
    atol: float,
) -> tuple[uv.Dim6UVChainResult, tuple[str, ...]]:
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always", RuntimeWarning)
        result = uv.match_dim6_uv_all_to_chain(
            params,
            LambdaNP=float(LambdaNP),
            convention=convention,
            include_bosonic=bool(include_bosonic),
            ew=ew,
            atol=float(atol),
        )
    return result, tuple(str(item.message) for item in caught)


def _result_payload(
    *,
    params: Mapping[str, Any],
    config: Mapping[str, Any],
    convention: uv.Dim6Convention,
    ew: uv.EWInputs,
    result: uv.Dim6UVChainResult,
    runtime_warnings: Sequence[str],
    fast_scan_text: str,
) -> dict[str, Any]:
    return {
        "timestamp": datetime.now().isoformat(timespec="seconds"),
        "params": _jsonify(params),
        "config": _jsonify(config),
        "convention": _jsonify(convention),
        "ew_inputs": _jsonify(ew),
        "result": _jsonify(result),
        "runtime_warnings": list(runtime_warnings),
        "fast_scan_wc_text": fast_scan_text,
    }


def _save_outputs(output_root: Path, payload: Mapping[str, Any], coeff_df: pd.DataFrame, triplet_df: pd.DataFrame) -> dict[str, Path]:
    out_dir = _ensure_output_run_dir(output_root)
    chain_json = out_dir / "uv_dim6_chain.json"
    coeff_csv = out_dir / "uv_dim6_coefficients.csv"
    triplet_csv = out_dir / "uv_dim6_wc_triplets.csv"
    fast_scan_txt = out_dir / "fast_scan_wc_text.txt"
    _write_json(chain_json, payload)
    coeff_df.to_csv(coeff_csv, index=False)
    triplet_df.to_csv(triplet_csv, index=False)
    fast_scan_txt.write_text(str(payload.get("fast_scan_wc_text", "")), encoding="utf-8")
    return {
        "run_dir": out_dir,
        "chain_json": chain_json,
        "coefficients_csv": coeff_csv,
        "wc_triplets_csv": triplet_csv,
        "fast_scan_wc_text": fast_scan_txt,
    }


def _render_input_panel(context: Any) -> dict[str, Any] | None:
    defaults = uv.EWInputs()
    if _k("params_text") not in st.session_state:
        st.session_state[_k("params_text")] = _format_json(_SAMPLE_S12)
    if _k("custom_convention_text") not in st.session_state:
        st.session_state[_k("custom_convention_text")] = _format_json(
            {field.name: 0.0 for field in fields(uv.Dim6Convention)}
        )

    with st.expander("Step 1. UV mediator parameters", expanded=True):
        b1, b2, b3 = st.columns(3)
        if b1.button("Load S12 sample", key=_k("sample_s12"), width="stretch"):
            st.session_state[_k("params_text")] = _format_json(_SAMPLE_S12)
        if b2.button("Load S12 + V7 sample", key=_k("sample_s12_v7"), width="stretch"):
            st.session_state[_k("params_text")] = _format_json(_SAMPLE_S12_V7)
        if b3.button("Clear", key=_k("clear_params"), width="stretch"):
            st.session_state[_k("params_text")] = "{}"
        params_text = st.text_area(
            "UV parameter JSON",
            key=_k("params_text"),
            height=230,
            help="JSON object keyed by mediator name. Couplings may be numbers or complex strings such as '1+0.2j'.",
        )
        with st.expander("Mediator parameter template", expanded=False):
            _show_dataframe(_parameter_template_dataframe(), height=360)

    with st.expander("Step 2. Matching controls", expanded=True):
        c1, c2, c3 = st.columns(3)
        LambdaNP = c1.number_input(
            "LambdaNP [GeV]",
            min_value=1.0,
            value=5.0e3,
            step=100.0,
            format="%.6g",
            key=_k("LambdaNP"),
        )
        include_bosonic = c2.checkbox("Include bosonic placeholders", value=True, key=_k("include_bosonic"))
        atol = c3.number_input(
            "Triplet zero cutoff",
            min_value=0.0,
            value=0.0,
            step=1.0e-18,
            format="%.3e",
            key=_k("atol"),
        )

        convention_mode = st.selectbox(
            "Dim6 convention",
            options=["Default zeros", "Unit benchmark", "Custom JSON"],
            index=0,
            key=_k("convention_mode"),
            help="Default zeros keeps unresolved pure-Higgs/OHD convention factors inactive.",
        )
        custom_convention_text = ""
        if convention_mode == "Custom JSON":
            custom_convention_text = st.text_area(
                "Custom Dim6Convention JSON",
                key=_k("custom_convention_text"),
                height=150,
            )

        with st.expander("Advanced EWInputs", expanded=False):
            e1, e2, e3, e4 = st.columns(4)
            LambdaEW = e1.number_input("LambdaEW [GeV]", value=float(defaults.LambdaEW), format="%.8g", key=_k("LambdaEW"))
            MZ = e2.number_input("MZ [GeV]", value=float(defaults.MZ), format="%.8g", key=_k("MZ"))
            e_charge = e3.number_input("e charge", value=float(defaults.e_charge), format="%.8g", key=_k("e_charge"))
            sin2thetaW = e4.number_input(
                "sin^2(theta_W)",
                min_value=0.0,
                max_value=1.0,
                value=float(defaults.sin2thetaW),
                step=0.0001,
                format="%.6f",
                key=_k("sin2thetaW"),
            )
            z_cols = st.columns(5)
            z_values = {}
            for col, name in zip(z_cols, sorted(_EW_COMPLEX_FIELDS)):
                with col:
                    z_values[name] = st.text_input(name, value="0.0", key=_k(name))

    if st.button("Run UV dim-6 bridge", type="primary", width="stretch", key=_k("run_bridge")):
        try:
            params = _parse_json_object(params_text, label="UV parameter JSON")
            convention = _build_convention(convention_mode, custom_convention_text)
            ew = _build_ew_inputs(
                {
                    "LambdaEW": LambdaEW,
                    "MZ": MZ,
                    "e_charge": e_charge,
                    "sin2thetaW": sin2thetaW,
                    **z_values,
                }
            )
            result, runtime_warnings = _run_chain(
                params=params,
                LambdaNP=float(LambdaNP),
                include_bosonic=bool(include_bosonic),
                convention=convention,
                ew=ew,
                atol=float(atol),
            )
            fast_scan_text = _fast_scan_text(result.wc_triplets)
            st.session_state[_k("last_result")] = {
                "params": params,
                "config": {
                    "LambdaNP": float(LambdaNP),
                    "include_bosonic": bool(include_bosonic),
                    "atol": float(atol),
                    "convention_mode": convention_mode,
                },
                "convention": convention,
                "ew": ew,
                "result": result,
                "runtime_warnings": runtime_warnings,
                "fast_scan_text": fast_scan_text,
            }
            st.success("UV bridge matching finished.")
        except Exception as exc:
            st.error(f"UV bridge matching failed: {exc}")
    return st.session_state.get(_k("last_result"))


def _render_result_panel(context: Any, cached: Mapping[str, Any] | None) -> None:
    if not cached:
        st.info("Run the UV dim-6 bridge to inspect SMEFT, LEFT, and fast-scan handoff outputs.")
        st.markdown(
            """
            <div class='soft-note'>
              This page mounts the UV dim-6 bridge as a UI layer. It does not modify the bridge formulas or convention diagnostics.
            </div>
            """,
            unsafe_allow_html=True,
        )
        return

    result: uv.Dim6UVChainResult = cached["result"]
    params = cached["params"]
    config = cached["config"]
    convention = cached["convention"]
    ew = cached["ew"]
    runtime_warnings = tuple(cached.get("runtime_warnings", ()))
    fast_scan_text = str(cached.get("fast_scan_text", ""))
    atol = float(config.get("atol", 0.0))

    metrics = [
        ("Active mediators", str(_active_mediator_count(params)), "entries in UV parameter JSON"),
        ("Nonzero SMEFT", str(_nonzero_count(result.smeft_hat, atol=1.0e-18)), "SMEFT_hat coefficients"),
        ("Nonzero LEFT", str(_nonzero_count(result.left_at_hadronic_tilde, atol=1.0e-18)), "hadronic-scale LEFT coefficients"),
        ("wc triplets", str(len(result.wc_triplets)), "CEvNS-pyEFT-ready nonzero keys"),
    ]
    _render_metrics(context, metrics)

    show_zero = st.checkbox("Show zero coefficients in tables", value=False, key=_k("show_zero"))
    coeff_df = _all_coefficients_dataframe(result, atol=1.0e-18, show_zero=bool(show_zero))
    triplet_df = _triplet_dataframe(result.wc_triplets)
    payload = _result_payload(
        params=params,
        config=config,
        convention=convention,
        ew=ew,
        result=result,
        runtime_warnings=runtime_warnings,
        fast_scan_text=fast_scan_text,
    )

    tabs = st.tabs(["Chain tables", "Fast-scan handoff", "Export", "Diagnostics"])
    with tabs[0]:
        st.caption("SMEFT_hat is dimensionless. SMEFT_tilde and LEFT_tilde are dimensionful in GeV powers.")
        sub_tabs = st.tabs(["SMEFT_hat", "SMEFT_tilde", "LEFT mu_EW", "LEFT mu_had", "wc_triplets"])
        with sub_tabs[0]:
            _show_dataframe(
                _coeff_dataframe(
                    result.smeft_hat,
                    uv.SMEFT_DIMENSIONS,
                    atol=1.0e-18,
                    show_zero=bool(show_zero),
                    stage="SMEFT_hat(mu_UV)",
                ),
                height=360,
            )
        with sub_tabs[1]:
            _show_dataframe(
                _coeff_dataframe(
                    result.smeft_tilde,
                    uv.SMEFT_DIMENSIONS,
                    atol=1.0e-18,
                    show_zero=bool(show_zero),
                    stage="SMEFT_tilde(mu_EW)",
                ),
                height=360,
            )
        with sub_tabs[2]:
            _show_dataframe(
                _coeff_dataframe(
                    result.left_at_ew_tilde,
                    uv.LEFT_DIMENSIONS,
                    atol=1.0e-18,
                    show_zero=bool(show_zero),
                    stage="LEFT_tilde(mu_EW)",
                ),
                height=360,
            )
        with sub_tabs[3]:
            _show_dataframe(
                _coeff_dataframe(
                    result.left_at_hadronic_tilde,
                    uv.LEFT_DIMENSIONS,
                    atol=1.0e-18,
                    show_zero=bool(show_zero),
                    stage="LEFT_tilde(mu_had)",
                ),
                height=360,
            )
        with sub_tabs[4]:
            if triplet_df.empty:
                st.warning("No nonzero LEFT wc_triplets survived the selected cutoff.")
            else:
                _show_dataframe(triplet_df, height=300)

    with tabs[1]:
        if fast_scan_text:
            st.text_area("Fast-scan compatible Wilson coefficients", value=fast_scan_text, height=160, key=_k("handoff_text"))
            c1, c2 = st.columns(2)
            if c1.button("Send to Fast scan input", width="stretch", key=_k("send_fast_scan")):
                st.session_state[FAST_WILSON_HANDOFF] = fast_scan_text
                st.success("Wilson text copied to Fast scan reconstruct input.")
            if c2.button("Send and open Fast scan", width="stretch", key=_k("send_open_fast_scan")):
                st.session_state[FAST_WILSON_HANDOFF] = fast_scan_text
                st.session_state["page"] = "app_fast_scan"
                st.rerun()
        else:
            st.warning("No fast-scan coefficient text is available because wc_triplets is empty.")

    with tabs[2]:
        output_root = _output_dir(context, _base_dir(context))
        json_bytes = _format_json(payload).encode("utf-8")
        coeff_bytes = coeff_df.to_csv(index=False).encode("utf-8")
        triplet_bytes = triplet_df.to_csv(index=False).encode("utf-8")
        c1, c2, c3 = st.columns(3)
        c1.download_button("Download chain JSON", json_bytes, "uv_dim6_chain.json", "application/json", key=_k("download_json"))
        c2.download_button(
            "Download coefficients CSV",
            coeff_bytes,
            "uv_dim6_coefficients.csv",
            "text/csv",
            key=_k("download_coeff_csv"),
        )
        c3.download_button(
            "Download wc_triplets CSV",
            triplet_bytes,
            "uv_dim6_wc_triplets.csv",
            "text/csv",
            key=_k("download_triplet_csv"),
        )
        st.download_button(
            "Download fast-scan Wilson text",
            fast_scan_text.encode("utf-8"),
            "fast_scan_wc_text.txt",
            "text/plain",
            key=_k("download_fast_scan_text"),
            disabled=not bool(fast_scan_text),
        )
        if st.button("Save outputs under app output directory", key=_k("save_outputs"), width="stretch"):
            outputs = _save_outputs(output_root, payload, coeff_df, triplet_df)
            st.success("UV dim-6 outputs saved.")
            st.json({name: str(path) for name, path in outputs.items()}, expanded=False)

    with tabs[3]:
        if result.warnings:
            for message in result.warnings:
                st.warning(message)
        if runtime_warnings:
            for message in runtime_warnings:
                st.warning(message)
        for note in result.notes:
            st.info(note)
        st.warning("Convention diagnostic note: this UI does not change convention factors or direct matching formulas.")
        if st.button("Run bridge smoke checks", key=_k("smoke_checks")):
            try:
                st.session_state[_k("smoke_check_result")] = uv.run_uv_dim6_smoke_checks()
            except Exception as exc:
                st.error(f"Smoke checks failed: {exc}")
        smoke = st.session_state.get(_k("smoke_check_result"))
        if smoke:
            checks = pd.DataFrame(smoke.get("checks", []))
            _show_dataframe(checks)
            st.json(_jsonify({"passed": smoke.get("passed"), "triplets": smoke.get("triplets", {})}), expanded=False)
        with st.expander("Raw chain payload", expanded=False):
            st.json(payload, expanded=False)


def render_page(context=None) -> None:
    _render_header(context)
    left, right = st.columns([1.0, 1.7], gap="large")
    with left:
        cached = _render_input_panel(context)
    with right:
        _render_result_panel(context, cached)



