"""Select, compile, persist and use the kernel bound to an experiment."""
from dataclasses import dataclass, replace
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4
import json

import numpy as np

from analysis.kernels.compiler import CompiledKernel
from analysis.kernels.interface_storage import load_compiled_kernel, save_compiled_kernel
from analysis.kernels.storage import load_fastscan_template, save_fastscan_template
from common.contracts.parameters import TheoryPoint
from experiments.loader import load_experiment
from experiments.runtime import compile_experiment, predict_experiment, resolve_numerics
from physics.sources.sns import LEGACY_COMPONENT_IDS

from .wilson import wilson_matrices


DATASETS = ("CsI2021", "CsI2017", "Ar2020")


@dataclass(frozen=True)
class KernelRun:
    experiment: object
    numerics: dict
    kernel: object
    path: Path | None = None

    @property
    def schema(self):
        if isinstance(self.kernel, CompiledKernel):
            return "interface_kernel_v1"
        return self.kernel["metadata"]["profile_schema"]

    @property
    def fingerprint(self):
        if isinstance(self.kernel, CompiledKernel):
            return self.kernel.record["dependency_fingerprint"]
        return self.kernel["metadata"]["identity"]


def open_experiment(dataset, context):
    return load_experiment(dataset, resources=context.data_dir.parent)


def build_kernel(experiment, numerics=None):
    settings = resolve_numerics(experiment.definition, "fast", numerics)
    return KernelRun(experiment, settings, compile_experiment(experiment, numerics=settings))


def fresh_directory(parent, stem):
    parent.mkdir(parents=True, exist_ok=True)
    return parent / f"{stem}-{datetime.now(timezone.utc):%Y%m%dT%H%M%S}-{uuid4().hex[:8]}"


def kernel_directories(context, extra=""):
    entries = [Path(line.strip()).expanduser() for line in extra.splitlines() if line.strip()]
    return [
        context.output_dir / "kernels",
        context.data_dir / "kernels",
        *(context.base_dir / entry for entry in entries),
    ]


def save_kernel(run, root):
    destination = fresh_directory(root, run.experiment.dataset_id)
    with TemporaryDirectory(prefix=".building-", dir=root) as working:
        staging = Path(working) / "bundle"
        staging.mkdir()
        payload = staging / "kernel.npz"
        if isinstance(run.kernel, CompiledKernel):
            save_compiled_kernel(payload, run.kernel)
        else:
            save_fastscan_template(payload, run.kernel)
        (staging / "app-kernel.json").write_text(json.dumps({
            "dataset": run.experiment.dataset_id,
            "schema": run.schema,
            "fingerprint": run.fingerprint,
            "numerics": run.numerics,
        }, indent=2), encoding="utf-8")
        staging.rename(destination)
    return destination / "kernel.npz"


def discover_kernels(directories):
    paths = set()
    for entry in directories:
        if entry.is_file():
            paths.add(entry.with_suffix(".npz"))
        elif entry.is_dir():
            for pattern in ("kernel.npz", "*fast_kernel.npz", "*fast_kernel.json"):
                paths.update(path.with_suffix(".npz") for path in entry.rglob(pattern)
                             if not any(part.startswith(".building-") for part in path.parts))
            paths.update(path for path in entry.glob("*.npz"))
    return sorted({path.resolve() for path in paths})


def describe_candidate(path):
    if not path.is_file():
        return "Referenced arrays are missing"
    record_path = path.with_name("app-kernel.json")
    if record_path.is_file():
        record = json.loads(record_path.read_text(encoding="utf-8"))
        return f"{record['dataset']} · {record['schema']}"
    if path.with_suffix(".json").is_file():
        metadata = json.loads(path.with_suffix(".json").read_text(encoding="utf-8"))
        return f"{metadata.get('dataset', '?')} · {metadata.get('profile_schema', 'legacy template')}"
    return "Single-file kernel · verified when opened"


def read_kernel(experiment, path):
    path = Path(path).with_suffix(".npz")
    if not path.is_file():
        raise FileNotFoundError(f"Kernel arrays are missing: {path}. Build a current kernel for {experiment.dataset_id}.")
    with np.load(path, allow_pickle=False) as archive:
        interface = "metadata" in archive and json.loads(str(archive["metadata"].item())).get("schema") == "interface_kernel_v1"
    record_path = path.with_name("app-kernel.json")
    app_record = json.loads(record_path.read_text(encoding="utf-8")) if record_path.is_file() else None
    if app_record and app_record["dataset"] != experiment.dataset_id:
        raise ValueError("Kernel dataset differs from the selected experiment")
    if interface:
        kernel = load_compiled_kernel(path, model=experiment.model)
        settings = {
            "n_er": kernel.numerics.n_er,
            "n_enu": kernel.numerics.n_enu,
            "n_pe_bin": kernel.numerics.n_observed_bin,
            "pe_step": kernel.numerics.observed_step,
        }
        if experiment.executor.settings(settings) != kernel.numerics:
            raise ValueError("Kernel integration settings differ from the selected experiment")
    else:
        kernel = load_fastscan_template(path)
        metadata = kernel["metadata"]
        if metadata.get("profile_schema") != "package_profile_kernel_v1" or metadata["dataset"] != experiment.dataset_id:
            raise ValueError("This kernel does not match the experiment's package profile; rebuild in Fast scan.")
        saved = metadata["numerics"]
        settings = {key: saved["n_pe_bin" if key == "n_obs_sub" else key]
                    for key in experiment.definition.numerical_profiles["fast"]}
    run = KernelRun(experiment, settings, kernel, path)
    if app_record and (app_record["schema"], app_record["fingerprint"], app_record["numerics"]) != (
        run.schema, run.fingerprint, run.numerics
    ):
        raise ValueError("APP kernel metadata differs from the saved kernel")
    return run


def predict_matrices(run, matrices, *, include_sm=True, weak_angle=None):
    if weak_angle is None:
        weak_angle = run.experiment.executor.default_point().sin2thetaW
    point = TheoryPoint(matrices, include_sm, weak_angle)
    return predict_experiment(run.experiment, parameters=point, backend="fast",
                              numerics=run.numerics, kernel=run.kernel)


def predict(run, coefficients, mode="all", *, include_sm=True, weak_angle=None, baseline=None):
    """Return source/isotope-resolved predictions and apply optional source injection."""
    matrices = wilson_matrices(coefficients, mode)
    prediction = predict_matrices(run, matrices, include_sm=include_sm, weak_angle=weak_angle)
    if mode not in LEGACY_COMPONENT_IDS or not matrices:
        return prediction
    if baseline is None:
        baseline = predict(run, {}, include_sm=include_sm, weak_angle=weak_angle)
    src_id = LEGACY_COMPONENT_IDS[mode]
    combined = prediction.combined_prediction
    baseline_counts = baseline.combined_prediction.components
    if set(combined.components) != set(baseline_counts) or not any(key[0] == src_id for key in baseline_counts):
        raise ValueError(f"The {mode} source component cannot be selected on this backend")
    parts = {key: values if key[0] == src_id else baseline_counts[key] for key, values in combined.components.items()}
    combined = replace(combined, components=parts, counts=sum(parts.values(), np.zeros_like(combined.counts)),
                       diagnostics={"np_source_selection": src_id})
    detector_names = tuple(prediction.detector_predictions)
    if len(detector_names) != 1:
        raise ValueError("Source selection requires a named single-detector prediction")
    return replace(prediction, combined_prediction=combined, detector_predictions={detector_names[0]: combined},
                   record={**prediction.record, "np_source_selection": src_id})

