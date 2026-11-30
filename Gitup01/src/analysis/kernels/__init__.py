"""Fast-kernel basis, builders, reconstruction, and storage helpers."""

from .basis import *  # noqa: F401,F403

_LAZY_EXPORTS = {
    "compile_fast": ("analysis.kernels.compiler", "compile_fast"),
    "fast_capability": ("analysis.kernels.compiler", "fast_capability"),
    "save_compiled_kernel": ("analysis.kernels.interface_storage", "save_compiled_kernel"),
    "load_compiled_kernel": ("analysis.kernels.interface_storage", "load_compiled_kernel"),
    "build_matrixized_kernel": ("analysis.kernels.builder", "build_matrixized_kernel"),
    "save_kernel": ("analysis.kernels.builder", "save_kernel"),
    "reconstruct_counts_from_kernel": ("analysis.kernels.reconstruction", "reconstruct_counts_from_kernel"),
    "reconstruct_real_events_from_full_kernel": ("analysis.kernels.reconstruction", "reconstruct_real_events_from_full_kernel"),
    "reconstruct_real_events_from_pair_templates": ("analysis.kernels.reconstruction", "reconstruct_real_events_from_pair_templates"),
    "build_fastscan_template": ("analysis.kernels.storage", "build_fastscan_template"),
    "save_fastscan_template": ("analysis.kernels.storage", "save_fastscan_template"),
    "load_fastscan_template": ("analysis.kernels.storage", "load_fastscan_template"),
    "discover_fastscan_templates": ("analysis.kernels.storage", "discover_fastscan_templates"),
    "reconstruct_saved_kernel": ("analysis.kernels.storage", "reconstruct_saved_kernel"),
}


def __getattr__(name: str):
    if name not in _LAZY_EXPORTS:
        raise AttributeError(name)
    import importlib

    module_name, attr_name = _LAZY_EXPORTS[name]
    value = getattr(importlib.import_module(module_name), attr_name)
    globals()[name] = value
    return value
