"""Evaluate a point with the existing CONUS+ reproduction and current engine."""
from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
import json
import sys


ROOT = Path(__file__).resolve().parents[3]
BENCHMARK = ROOT / "workflows/reproductions/CONUS_Plus/conusplus_kkl_run1"
INPUTS = Path("data/experiments/CONUS_Plus/conusplus_kkl_run1")
OBSERVED = Path("data/benchmarks/CONUS_Plus/conusplus_kkl_run1/nsi_response_20261106/statistics_input.csv")
RESOURCES = (
    INPUTS / "input_choices.json",
    INPUTS / "reactor_flux_default.csv",
    INPUTS / "kopeikin_low_energy_transcribed.csv",
    Path("data/responses/responses_all.json"),
    OBSERVED,
)


def checked_resources():
    expected = json.loads((BENCHMARK / "LOCAL_INPUTS.json").read_text(encoding="utf-8"))["files"]
    verified = {}
    for relative in RESOURCES:
        path = ROOT / relative
        actual = sha256(path.read_bytes()).hexdigest()
        if expected[relative.as_posix()] != actual:
            raise ValueError(f"CONUS+ benchmark input differs from its adopted version: {relative}")
        verified[relative.as_posix()] = actual
    return verified


def evaluate(backend, n_er, n_enu, couplings):
    """Run the current checkout against the benchmark's pinned numerical inputs."""
    resources = checked_resources()

    # These existing benchmark modules are loaded only in the dedicated child
    # process. Their batch runners and historical output paths are not invoked.
    sys.path.insert(0, str(BENCHMARK / "nsi_response"))
    import nsi_model
    import sm_model
    from benchmark_nsi import profile, SIGMA_ALPHA
    from experiments.prediction.predict import predict
    from analysis.kernels.compiler import compile_fast
    from analysis.kernels.fingerprint import implementation_hashes
    import numpy as np

    model = nsi_model.model()
    point = nsi_model.point(**couplings)
    settings = sm_model.settings(n_er, n_enu)
    if backend == "fast":
        kernel = compile_fast(model, numerics=settings, basis_keys=nsi_model.BASIS)
        result = predict(model, parameters=point, numerics=settings, backend=backend, compiled=kernel)
    else:
        result = predict(model, parameters=point, numerics=settings, backend=backend)
    observed = np.genfromtxt(ROOT / OBSERVED, delimiter=",", names=True, encoding="utf-8")
    axis = result.axes[0]
    np.testing.assert_array_equal(observed["energy_low_eVee"], axis.edges[:-1])
    np.testing.assert_array_equal(observed["energy_high_eVee"], axis.edges[1:])
    fit = profile(result.counts, observed["observed_signed_excess"], observed["sigma_primary_mean"])
    rows = [
        {"left": lo, "right": hi, "events": count,
         "observed_signed_excess_per_kg_per_bin": data, "sigma_mean_per_kg_per_bin": error}
        for lo, hi, count, data, error in zip(axis.edges[:-1], axis.edges[1:], result.counts,
                                           observed["observed_signed_excess"], observed["sigma_primary_mean"])
    ]
    metadata = {
        "dataset": "conusplus_kkl_run1",
        "analysis": "CONUS+ Response benchmark on the current local engine",
        "axis": f"{axis.name} [{axis.unit}]", "backend": backend,
        "n_er": n_er, "n_enu": n_enu, "couplings": couplings,
        "sin2thetaW": point.sin2thetaW, "profile_chi2": fit.chi2, "alpha": fit.alpha, "pull_sigma": SIGMA_ALPHA,
        "statistics": "digitized signed excess, mean errors and one Gaussian signal-normalization pull",
        "provenance": "candidate benchmark; PARTIAL",
        "resources": resources,
        "implementations": implementation_hashes(model),
        "benchmark_code": {name: sha256(Path(module.__file__).read_bytes()).hexdigest()
                           for name, module in {"sm_assembly": sys.modules["calculate_sm"], "nsi_assembly": nsi_model,
                                                "statistics": sys.modules["benchmark_nsi"]}.items()},
    }
    return {"rows": rows, "metadata": metadata}


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--backend", choices=("slow", "fast"), required=True)
    parser.add_argument("--n-er", type=int, required=True)
    parser.add_argument("--n-enu", type=int, required=True)
    parser.add_argument("--couplings", default="{}")
    args = parser.parse_args()
    print(json.dumps(evaluate(args.backend, args.n_er, args.n_enu, json.loads(args.couplings)), allow_nan=False))


if __name__ == "__main__":
    main()
