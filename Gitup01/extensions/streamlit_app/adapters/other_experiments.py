"""Adapters for the independent CONUS+ and solar experiment routes."""
import json
import subprocess
import sys
from pathlib import Path

from experiments.package_loader import load_experiment_package
from experiments.runtime import compile_experiment, evaluate_experiment, predict_experiment
from experiments.solar_mean_map import with_pandax_mean_map
from experiments.solar_nsi import load_solar_nsi
from experiments.solar_nuclear import with_solar_nuclear_response
from experiments.solar_singlebin import load_singlebin
from experiments.solar_vector import with_solar_light_vector
from physics.theory.li2026.ee_vector_nsi import nsi_point


SOLAR_PACKAGES = {
    "PandaX-4T": ("PandaX4T", "PandaX4T_2024_US2"),
    "XENONnT": ("XENONnT", "XENONnT_2024_SolarB8"),
}
SOLAR_SAMPLES = {"PandaX-4T": ("PandaX_US2", "PandaX_paired"), "XENONnT": ("XENONnT",)}
CONUS_COORDINATES = (
    "epsilon_ee_uV", "epsilon_ee_dV",
    "epsilon_emu_uV", "epsilon_emu_dV", "epsilon_etau_uV", "epsilon_etau_dV",
)


def prepare_solar(context, detector, analysis, *, sample, tail, propagation, composition, vector):
    data = context.data_dir
    if analysis == "Single-bin SM":
        return load_singlebin(sample, root=data.parent, tail_mode=tail)
    if analysis == "Single-bin electron NSI":
        return load_solar_nsi(sample, root=data.parent, propagation=propagation, tail_mode=tail, composition=composition)
    package = data / "experiments" / Path(*SOLAR_PACKAGES[detector])
    experiment = load_experiment_package(package)
    if analysis == "Multibin light vector (KN)":
        return with_solar_light_vector(experiment, **vector)
    if analysis != "Multibin SM (nuclear response)":
        raise ValueError(f"Unknown solar analysis: {analysis}")
    if detector == "PandaX-4T":
        experiment = with_pandax_mean_map(experiment, qy_file=package / "detector/pandax_qy_nominal.txt")
    return with_solar_nuclear_response(experiment, response_file=context.responses_path)


def solar_point(experiment, numerics, *, backend="slow", epsilons=None):
    point = None
    if epsilons is not None:
        angle = experiment.executor.default_point().sin2thetaW
        point = nsi_point(*epsilons, sin2thetaW=angle)
    kernel = compile_experiment(experiment, numerics=numerics) if backend == "fast" else None
    result = predict_experiment(experiment, parameters=point, numerics=numerics, backend=backend, kernel=kernel)
    prediction = result.combined_prediction
    axis = prediction.axes[0]
    rows = [{"left": float(lo), "right": float(hi), "events": float(count)}
            for lo, hi, count in zip(axis.edges[:-1], axis.edges[1:], prediction.counts)]
    components = [{"run": run, "source": source, "isotope": isotope, "bin": index, "events": float(count)}
                  for run, detector in result.detector_predictions.items()
                  for (source, isotope), values in detector.components.items()
                  for index, count in enumerate(values, start=1)]
    metadata = {
        "dataset": result.dataset_id, "analysis_revision": result.analysis_revision,
        "axis": f"{axis.name} [{axis.unit}]", "backend": backend, "numerics": numerics,
        "analysis_fingerprint": result.analysis_fingerprint, "physics_fingerprint": result.physics_fingerprint,
        "resource_sha256": {name: record["sha256"] for name, record in experiment.record["resources"].items()},
        "capabilities": dict(experiment.definition.capabilities),
    }
    if kernel is not None:
        metadata["kernel"] = kernel.record["representation"]
    if epsilons is not None:
        metadata["epsilon_ee_uV"], metadata["epsilon_ee_dV"] = epsilons
    if experiment.definition.statistics is not None:
        diagnostics = prediction.diagnostics
        bounds_key = "full_signal_bounds" if "full_signal_bounds" in diagnostics else "full_interval_events"
        metadata.update(coverage_complete=diagnostics["coverage_complete"],
                        experimental_efficiency_coverage_complete=diagnostics["experimental_efficiency_coverage_complete"],
                        full_signal_bounds=list(diagnostics[bounds_key]))
        if diagnostics["coverage_complete"]:
            fit = evaluate_experiment(experiment, result)
            metadata.update(profile_chi2=fit.chi2, alpha=fit.alpha,
                            statistics_fingerprint=fit.record["statistics_fingerprint"])
        else:
            metadata["statistics"] = "Partial acceptance; full fitted-signal likelihood unavailable."
    return {"rows": rows, "components": components, "metadata": metadata}


def conus_point(backend, n_er, n_enu, couplings):
    script = Path(__file__).with_name("conus_point.py")
    try:
        result = subprocess.run(
            [sys.executable, "-B", "-X", "utf8", str(script), "--backend", backend, "--n-er", str(n_er),
             "--n-enu", str(n_enu), "--couplings", json.dumps(couplings, allow_nan=False)],
            capture_output=True, encoding="utf-8", timeout=600, check=True,
        )
    except subprocess.CalledProcessError as error:
        lines = error.stderr.splitlines()
        message = lines[-1] if lines else str(error)
        raise ValueError(f"CONUS+ benchmark could not run: {message}") from error
    except subprocess.TimeoutExpired as error:
        raise ValueError("CONUS+ exceeded the time limit. Select a smaller integration grid.") from error
    return json.loads(result.stdout)
