from __future__ import annotations

import importlib.util
import inspect
import sys
import traceback
from collections import OrderedDict
from dataclasses import dataclass
from pathlib import Path
from types import ModuleType
from typing import Any, Callable, Iterable, Optional, Sequence

import streamlit as st

from common.foundation.paths import resource_root, responses_path


APP_FILE = Path(__file__).resolve()
APP_DIR = APP_FILE.parent
PROJECT_ROOT = APP_DIR.parent.parent
PAGES_DIR = APP_DIR / "app_pages"
APP_PACKAGE = "cevns_streamlit_app"
PAGE_FILES = (
    "app_overview.py", "app_cross_section.py", "app_differential_event.py",
    "app_fast_scan.py", "app_chi2_2d.py", "app_cutoff_from_existing_kernel.py",
    "app_uv_dim6.py", "app_other_experiments.py",
)


APP_TITLE = "CEvNS - pyEFT"
APP_SUBTITLE = "An end-to-end EFT platform for coherent elastic neutrino-nucleus scattering"
APP_SCOPE = "Wilson coefficients -> fast scan kernels -> detector event counts -> profiled chi-square / cutoff limits"
PAPER_REF = "Li, Song, Tang, Yu (2026), arXiv:2601.19883"

GROUP_ORDER = (
    "Overview",
    "Direct Physics",
    "Fast Scan Workflow",
    "Experiments",
    "Chi-square / Constraints",
    "EFT Tools",
    "Other",
)


@dataclass(frozen=True)
class PageModule:
    page_key: str
    module_name: str
    file_name: str
    title: str
    description: str
    order: int
    group: str
    nav_label: str
    module: ModuleType


@dataclass(frozen=True)
class AppContext:
    app_dir: Path
    base_dir: Path
    responses_path: Path
    data_dir: Path
    output_dir: Path
    pages: tuple[PageModule, ...]
    render_page_header: Callable[..., None]
    render_metric_cards: Callable[..., None]
    render_module_cards: Callable[..., None]


def apply_theme() -> None:
    st.markdown(
        """
        <style>
        :root {
            --bg: #f5f7fb;
            --card: #ffffff;
            --border: #dfe6f3;
            --text: #23314f;
            --muted: #5f6c84;
            --brand: #3d73dd;
            --brand-2: #5b8ef3;
            --soft: #edf4ff;
            --green: #1f9d6d;
        }
        .stApp { background: var(--bg); }
        .block-container {
            max-width: 1500px;
            padding-top: 3.2rem !important;
            padding-bottom: 2rem;
        }
        h1, h2, h3, h4, h5, h6 { color: var(--text); }
        p, li, div, label, .stMarkdown, .stCaption { color: var(--text); }
        [data-testid="stSidebar"] {
            background: linear-gradient(180deg, #f7f9fd 0%, #f3f6fb 100%);
            border-right: 1px solid var(--border);
        }
        [data-testid="stSidebar"] .block-container {
            padding-top: 1rem;
            padding-bottom: 1rem;
        }
        .sidebar-brand {
            background: var(--card);
            border: 1px solid var(--border);
            border-radius: 18px;
            padding: 0.9rem 0.95rem;
            box-shadow: 0 8px 18px rgba(20, 40, 90, 0.04);
            margin-bottom: 0.85rem;
        }
        .sidebar-brand h3 {
            margin: 0 0 0.25rem 0;
            font-size: 1.2rem;
            font-weight: 800;
        }
        .sidebar-brand p {
            margin: 0;
            color: var(--muted);
            font-size: 0.88rem;
            line-height: 1.35;
        }
        .nav-group-title {
            font-size: 0.78rem;
            color: var(--muted);
            text-transform: uppercase;
            letter-spacing: 0.05em;
            margin-top: 1rem;
            margin-bottom: 0.35rem;
            font-weight: 700;
        }
        .hero-title {
            font-size: 2.35rem;
            font-weight: 800;
            line-height: 1.12;
            color: var(--text);
            margin-bottom: 0.3rem;
        }
        .hero-subtitle {
            color: var(--muted);
            font-size: 1.02rem;
            line-height: 1.45;
        }
        .badge {
            display: inline-block;
            background: var(--soft);
            color: var(--brand);
            border: 1px solid #cfe0ff;
            border-radius: 999px;
            padding: 0.26rem 0.58rem;
            margin: 0.12rem;
            font-size: 0.78rem;
            font-weight: 700;
            white-space: nowrap;
        }
        .status-chip {
            display: inline-block;
            background: #eaf8f1;
            color: var(--green);
            border: 1px solid #cceedd;
            border-radius: 999px;
            padding: 0.28rem 0.62rem;
            font-size: 0.78rem;
            font-weight: 800;
        }
        .paper-note, .soft-note, .handoff-box {
            background: linear-gradient(180deg, #ffffff 0%, #f8fbff 100%);
            border: 1px solid var(--border);
            border-radius: 18px;
            padding: 0.9rem 1rem;
            margin: 0.85rem 0;
            box-shadow: 0 8px 18px rgba(20, 40, 90, 0.04);
        }
        .mini-metric, .module-card, .workflow-box {
            background: var(--card);
            border: 1px solid var(--border);
            box-shadow: 0 8px 18px rgba(20, 40, 90, 0.04);
        }
        .mini-metric {
            border-radius: 18px;
            min-height: 100px;
            padding: 0.82rem 0.9rem;
        }
        .mini-metric .label {
            color: var(--muted);
            font-size: 0.76rem;
            font-weight: 800;
            text-transform: uppercase;
            letter-spacing: 0.04em;
        }
        .mini-metric .value {
            margin-top: 0.25rem;
            color: var(--text);
            font-size: 1.25rem;
            font-weight: 800;
        }
        .mini-metric .sub {
            margin-top: 0.2rem;
            color: var(--muted);
            font-size: 0.82rem;
            line-height: 1.3;
        }
        .module-card {
            border-radius: 20px;
            min-height: 155px;
            padding: 1rem;
            margin-bottom: 0.85rem;
        }
        .module-card h4 {
            margin: 0 0 0.35rem 0;
            font-size: 1rem;
            font-weight: 800;
        }
        .module-card p {
            color: var(--muted);
            font-size: 0.9rem;
            line-height: 1.35;
            min-height: 3.1rem;
        }
        .workflow-box {
            border-radius: 22px;
            padding: 0.9rem;
            min-height: 180px;
        }
        .workflow-title {
            font-weight: 800;
            color: var(--text);
            margin-bottom: 0.6rem;
        }
        .workflow-pill {
            background: #f7faff;
            border: 1px solid #d8e6ff;
            border-radius: 999px;
            padding: 0.32rem 0.52rem;
            margin: 0.35rem 0;
            color: var(--muted);
            font-size: 0.84rem;
            text-align: center;
        }
        .section-kicker {
            color: var(--brand);
            text-transform: uppercase;
            letter-spacing: 0.06em;
            font-size: 0.72rem;
            font-weight: 800;
            margin-bottom: 0.25rem;
        }
        div[data-testid="stExpander"] {
            border: 1px solid var(--border);
            border-radius: 14px;
            background: #fbfdff;
        }
        button[kind="primary"] {
            border-radius: 12px !important;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def safe_key(text: str) -> str:
    return "".join(ch if ch.isalnum() else "_" for ch in str(text)).strip("_").lower() or "page"


def normalize_path(text: str | Path, *, base_dir: Path, default: Optional[Path] = None) -> Path:
    raw = str(text).strip()
    if not raw:
        return Path(default or base_dir).resolve()
    path = Path(raw).expanduser()
    if not path.is_absolute():
        path = base_dir / path
    return path.resolve()


def default_paths() -> dict[str, Path]:
    root = PROJECT_ROOT if (PROJECT_ROOT / "data" / "experiments").is_dir() else resource_root()
    return {
        "base_dir": PROJECT_ROOT,
        "responses_path": responses_path(root),
        "data_dir": root / "data",
        "output_dir": Path.home() / "CEvNS-pyEFT" / "app_outputs",
    }


def default_path_inputs() -> dict[str, str]:
    return {
        "base_dir": ".",
        "responses_path": str(default_paths()["responses_path"]),
        "data_dir": str(default_paths()["data_dir"]),
        "output_dir": str(default_paths()["output_dir"]),
    }


def render_sidebar_brand() -> None:
    st.sidebar.markdown(
        f"<div class='sidebar-brand'><h3>{APP_TITLE}</h3><p>{APP_SUBTITLE}</p></div>",
        unsafe_allow_html=True,
    )


def render_badges(items: Sequence[str]) -> None:
    html = "".join(f"<span class='badge'>{item}</span>" for item in items if str(item).strip())
    if html:
        st.markdown(html, unsafe_allow_html=True)


def render_page_header(
    title: str,
    subtitle: str = "",
    badges: Sequence[str] = (),
    status: str | None = None,
) -> None:
    left, right = st.columns([1.7, 1.0], gap="large")
    with left:
        st.markdown(f"<div class='hero-title'>{title}</div>", unsafe_allow_html=True)
        if subtitle:
            st.markdown(f"<div class='hero-subtitle'>{subtitle}</div>", unsafe_allow_html=True)
    with right:
        if status:
            st.markdown(
                f"<div style='text-align:right; margin-bottom:0.45rem;'><span class='status-chip'>{status}</span></div>",
                unsafe_allow_html=True,
            )
        if badges:
            html = "".join(f"<span class='badge'>{item}</span>" for item in badges if str(item).strip())
            st.markdown(f"<div style='text-align:right'>{html}</div>", unsafe_allow_html=True)


def render_metric_cards(items: Sequence[tuple[str, str, str]]) -> None:
    if not items:
        return
    cols = st.columns(len(items), gap="small")
    for col, (label, value, sub) in zip(cols, items):
        with col:
            st.markdown(
                f"""
                <div class='mini-metric'>
                  <div class='label'>{label}</div>
                  <div class='value'>{value}</div>
                  <div class='sub'>{sub}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )


def render_module_cards(pages: Sequence[PageModule]) -> None:
    visible = [p for p in pages if p.file_name != "app_overview.py"]
    if not visible:
        st.info("No modules have been passed to the Overview context yet.")
        return
    for i in range(0, len(visible), 3):
        row = visible[i : i + 3]
        cols = st.columns(3, gap="small")
        for col, page in zip(cols, row):
            with col:
                desc = page.description or page.title
                st.markdown(
                    f"""
                    <div class='module-card'>
                      <h4>{page.nav_label}</h4>
                      <p>{desc}</p>
                      <span class='badge'>{page.group}</span>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )


def render_load_errors(errors: Sequence[tuple[str, str]]) -> None:
    if not errors:
        return
    with st.expander("Page load errors", expanded=False):
        for file_name, message in errors:
            st.warning(file_name)
            st.code(message, language=None)


def _load_module_from_path(path: Path) -> ModuleType:
    if APP_PACKAGE not in sys.modules:
        spec = importlib.util.spec_from_file_location(
            APP_PACKAGE, APP_DIR / "__init__.py", submodule_search_locations=[str(APP_DIR)]
        )
        if spec is None or spec.loader is None:
            raise ImportError(f"Cannot load the Streamlit package in {APP_DIR}")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        sys.modules[APP_PACKAGE] = module
    return importlib.import_module(f"{APP_PACKAGE}.app_pages.{path.stem}")


def _iter_app_module_paths() -> Iterable[Path]:
    return (PAGES_DIR / name for name in PAGE_FILES)


def discover_page_modules() -> tuple[tuple[PageModule, ...], tuple[tuple[str, str], ...]]:
    pages: list[PageModule] = []
    errors: list[tuple[str, str]] = []
    for path in _iter_app_module_paths():
        try:
            if path.resolve().parent != PAGES_DIR:
                continue
            module = _load_module_from_path(path)
            render_fn = getattr(module, "render_page", None)
            if not callable(render_fn):
                continue
            title = str(getattr(module, "PAGE_TITLE", path.stem)).strip()
            group = str(getattr(module, "PAGE_GROUP", "Other")).strip() or "Other"
            nav_label = str(getattr(module, "NAV_LABEL", title)).strip() or title
            pages.append(
                PageModule(
                    page_key=path.stem,
                    module_name=module.__name__,
                    file_name=path.name,
                    title=title,
                    description=str(getattr(module, "PAGE_DESCRIPTION", "")).strip(),
                    order=int(getattr(module, "PAGE_ORDER", 100)),
                    group=group,
                    nav_label=nav_label,
                    module=module,
                )
            )
        except Exception:
            errors.append((path.name, traceback.format_exc()))
    pages.sort(key=lambda p: (p.order, p.nav_label.lower()))
    return tuple(pages), tuple(errors)


def build_nav_groups(pages: Sequence[PageModule]) -> OrderedDict[str, list[PageModule]]:
    grouped: OrderedDict[str, list[PageModule]] = OrderedDict((group, []) for group in GROUP_ORDER)
    for page in pages:
        grouped.setdefault(page.group, []).append(page)
    return OrderedDict((group, values) for group, values in grouped.items() if values)


def _default_page_key(pages: Sequence[PageModule]) -> str:
    for page in pages:
        if page.file_name == "app_overview.py":
            return page.page_key
    return pages[0].page_key if pages else ""


def render_sidebar(pages: tuple[PageModule, ...]) -> AppContext:
    defaults = default_paths()
    default_inputs = default_path_inputs()
    render_sidebar_brand()
    with st.sidebar.expander("**Paths and shared settings**  \n:red[Set paths before running.]", expanded=True):
        base_input = st.text_input(
            "Workflow base directory",
            value=default_inputs["base_dir"],
            key="cevns_pyeft_release_workflow_base_dir",
        )
        base_dir = normalize_path(base_input, base_dir=PROJECT_ROOT, default=defaults["base_dir"])
        responses_input = st.text_input(
            "responses_all.json path",
            value=default_inputs["responses_path"],
            key="cevns_pyeft_release_responses_path",
        )
        responses_path = normalize_path(responses_input, base_dir=base_dir, default=defaults["responses_path"])
        data_input = st.text_input(
            "Shared data directory",
            value=default_inputs["data_dir"],
            key="cevns_pyeft_release_data_dir",
        )
        data_dir = normalize_path(data_input, base_dir=base_dir, default=defaults["data_dir"])
        output_input = st.text_input(
            "App output directory",
            value=default_inputs["output_dir"],
            key="cevns_pyeft_release_output_dir",
        )
        output_dir = normalize_path(output_input, base_dir=base_dir, default=defaults["output_dir"])

    st.sidebar.divider()
    current = st.session_state.get("page", _default_page_key(pages))
    if current not in {p.page_key for p in pages}:
        current = _default_page_key(pages)
        st.session_state["page"] = current

    for group, group_pages in build_nav_groups(pages).items():
        st.sidebar.markdown(f"<div class='nav-group-title'>{group}</div>", unsafe_allow_html=True)
        for page in group_pages:
            active = page.page_key == current
            if st.sidebar.button(
                page.nav_label,
                key=f"nav_{safe_key(page.page_key)}",
                use_container_width=True,
                type="primary" if active else "secondary",
            ):
                st.session_state["page"] = page.page_key
                st.rerun()

    return AppContext(
        app_dir=APP_DIR,
        base_dir=base_dir,
        responses_path=responses_path,
        data_dir=data_dir,
        output_dir=output_dir,
        pages=pages,
        render_page_header=render_page_header,
        render_metric_cards=render_metric_cards,
        render_module_cards=render_module_cards,
    )


def call_render_page(render_fn: Callable[..., Any], context: AppContext) -> Any:
    try:
        signature = inspect.signature(render_fn)
    except (TypeError, ValueError):
        return render_fn(context)
    if not signature.parameters:
        return render_fn()
    return render_fn(context)


def main() -> None:
    st.set_page_config(
        page_title=APP_TITLE,
        page_icon="CEvNS",
        layout="wide",
        initial_sidebar_state="expanded",
    )
    apply_theme()
    pages, errors = discover_page_modules()
    if not pages:
        st.error("No page modules were discovered. Add app_*.py modules with render_page(context).")
        render_load_errors(errors)
        return
    context = render_sidebar(pages)
    render_load_errors(errors)
    selected_key = st.session_state.get("page", _default_page_key(pages))
    selected = next((page for page in pages if page.page_key == selected_key), pages[0])
    render_fn = getattr(selected.module, "render_page")
    call_render_page(render_fn, context)


if __name__ == "__main__":
    main()

