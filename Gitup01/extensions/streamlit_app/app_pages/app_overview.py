from __future__ import annotations

from pathlib import Path
from typing import Any, Sequence

import streamlit as st


PAGE_TITLE = "Overview"
PAGE_DESCRIPTION = "Landing page for the mounted CEvNS-pyEFT CEvNS workflow."
PAGE_GROUP = "Overview"
PAGE_ORDER = 0
NAV_LABEL = "Overview"

APP_TITLE = "CEvNS - pyEFT"
APP_SCOPE = "Wilson coefficients -> fast scan kernels -> detector event counts -> profiled chi-square / cutoff limits"
PAPER_REF = "Li, Song, Tang, Yu (2026), arXiv:2601.19883"


def _call_or_fallback(context: Any, name: str, fallback, *args, **kwargs):
    fn = getattr(context, name, None)
    if callable(fn):
        return fn(*args, **kwargs)
    return fallback(*args, **kwargs)


def _fallback_header(title: str, subtitle: str = "", badges: Sequence[str] = (), status: str | None = None) -> None:
    st.title(title)
    if subtitle:
        st.caption(subtitle)
    if status:
        st.info(status)
    if badges:
        st.caption(" | ".join(str(x) for x in badges))


def _fallback_metrics(items: Sequence[tuple[str, str, str]]) -> None:
    cols = st.columns(len(items), gap="small")
    for col, (label, value, sub) in zip(cols, items):
        with col:
            st.metric(label, value, help=sub)


def _fallback_module_cards(pages: Sequence[Any]) -> None:
    for page in pages:
        if getattr(page, "file_name", "") == "app_overview.py":
            continue
        st.write(f"**{getattr(page, 'nav_label', getattr(page, 'title', 'Page'))}**")
        st.caption(getattr(page, "description", ""))


def _workflow() -> None:
    steps = [
        ("1. Fast scan templates", ["Build CsI kernel", "Build Ar2020 kernel", "Save .npz/.json"]),
        ("2. Event counts", ["Load kernel pair", "Set Wilson coefficients", "Export binned spectra"]),
        ("3. Chi-square", ["2D scans", "Ar / CsI likelihood", "Paper-style contours"]),
        ("4. Cutoff", ["Preview ranges", "Manual/final scan", "Export limits"]),
    ]
    cols = st.columns([1, 0.18, 1, 0.18, 1, 0.18, 1], gap="small")
    for i, (title, pills) in enumerate(steps):
        with cols[i * 2]:
            pill_html = "".join(f"<div class='workflow-pill'>{item}</div>" for item in pills)
            st.markdown(
                f"<div class='workflow-box'><div class='workflow-title'>{title}</div>{pill_html}</div>",
                unsafe_allow_html=True,
            )
        if i < len(steps) - 1:
            with cols[i * 2 + 1]:
                st.markdown(
                    "<div style='height:180px; display:flex; align-items:center; justify-content:center; font-size:2rem; color:#7da3ee;'>-&gt;</div>",
                    unsafe_allow_html=True,
                )


def render_page(context=None) -> None:
    responses_path = Path(getattr(context, "responses_path", "responses_all.json"))
    pages = tuple(getattr(context, "pages", ()))
    dataset_badge = "Dataset: per-page / joint configurable"
    badges = [dataset_badge, f"Responses: {responses_path.name}", PAPER_REF]

    _call_or_fallback(
        context,
        "render_page_header",
        _fallback_header,
        APP_TITLE,
        APP_SCOPE,
        badges=badges,
        status="Mounted app shell",
    )

    st.markdown(
        f"""
        <div class='paper-note'>
          <strong>Purpose.</strong>
          This CEvNS-pyEFT entry point keeps the app shell separate from mounted pages.
          Use the repository data directory as the handoff location from fast-scan kernels
          to event counts, chi-square, and cutoff pages.
        </div>
        """,
        unsafe_allow_html=True,
    )

    _call_or_fallback(
        context,
        "render_metric_cards",
        _fallback_metrics,
        [
            ("Mounted pages", str(len(pages)), "same-directory app_*.py modules"),
            ("Workflow handoff", ".npz + .json", "matrixized kernel pair"),
            ("Primary sequence", "Scan -> Counts -> Chi-square", "fast scan appears before counts"),
            ("File layout", "Mounted app", "app.py shell plus local pages"),
        ],
    )

    st.markdown("### Workflow")
    _workflow()

    st.markdown("### Mounted calculation modules")
    _call_or_fallback(context, "render_module_cards", _fallback_module_cards, pages)
