"""Shared Streamlit controls for choosing verified Fast kernels."""
from pathlib import Path

import streamlit as st

from .kernels import describe_candidate, discover_kernels, kernel_directories, open_experiment, read_kernel


def choose_paths(context, datasets, key):
    extra = st.text_area("Additional kernel files or directories, one per line", key=f"{key}_directories")
    candidates = discover_kernels(kernel_directories(context, extra))
    if candidates:
        with st.expander("Discovered kernels"):
            for path in candidates:
                try:
                    description = describe_candidate(path)
                except (ValueError, OSError, KeyError) as error:
                    description = str(error)
                st.text(f"{description}  {path}")
    options = [None, *(str(path) for path in candidates if path.is_file())]
    return {
        dataset: st.selectbox(f"{dataset} kernel", options,
                              format_func=lambda path: str(path) if path else "Choose a saved kernel",
                              key=f"{key}_{dataset}")
        for dataset in datasets
    }


def load_runs(context, paths):
    missing = [dataset for dataset, path in paths.items() if path is None]
    if missing:
        raise ValueError("Select a saved Fast kernel for " + ", ".join(missing))
    return {dataset: read_kernel(open_experiment(dataset, context), Path(path)) for dataset, path in paths.items()}
