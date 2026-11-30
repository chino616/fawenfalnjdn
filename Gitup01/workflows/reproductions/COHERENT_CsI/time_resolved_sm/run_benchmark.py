"""CsI2021 SM forward benchmark through the main project's Slow interfaces.

The old source-only time-profile/acceptance modules are reused read-only.
No production model, input package, frozen reference or nuclear table is edited.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone, timedelta
from dataclasses import asdict
import hashlib
import importlib.util
import json
from pathlib import Path
import platform
import sys
import time
from types import SimpleNamespace

import numpy as np

ROOT = Path(__file__).resolve().parents[4]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT)]
LOCAL_TIME = ROOT / "workflows/reproductions/COHERENT_CsI/time_resolved_common"
LOCAL_ANALYSIS_DATA = ROOT / "data/experiments/COHERENT_CsI/CsI2021/time_resolved"

from common.contracts.modules import ModuleDescriptor
from common.contracts.interaction import DifferentialCrossSection
from common.contracts.observation import Axis, Binning
from common.contracts.parameters import IntegrationSettings, TheoryPoint
from common.contracts.source import DetectorFluence, EnergySupport, FluenceLine, IntegratedRunReference, IncidentStateBatch
from common.contracts.validation import plain
from experiments.prediction.model import ExperimentModel
from experiments.prediction.predict import predict
from experiments.detectors.csi2021 import CsI2021Efficiency, CsI2021EfficiencyParams, CsI2021Observation, CsIGammaResponse
from experiments.detectors.selection import LegacyComponentAcceptance
from physics.sources.composable import CallableFluenceComponent, IntegratedFluenceSource
from physics.sources.sns import ConstantSNSState, LEGACY_COMPONENT_IDS
from physics.targets.materials import csi_target_inventory
from physics.theory.li2026.adapter import Li2026LegacyInteraction


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write_json(path, value):
    Path(path).write_text(json.dumps(plain(value), ensure_ascii=False, indent=2, allow_nan=False) + "\n",
                          encoding="utf-8", newline="\n")


def inputs(onboarding):
    register = json.loads((onboarding / "P00_SOURCE_REGISTER.yaml").read_text(encoding="utf-8"))
    ledger = json.loads((onboarding / "P01_EVIDENCE_LEDGER.yaml").read_text(encoding="utf-8"))
    claims = {row["claim_id"]: row for row in ledger["claims"]}
    for source in register["sources"]:
        if sha(ROOT / source["uri_or_path"]) != source["sha256"]:
            raise ValueError("Source fingerprint mismatch: " + source["source_id"])
    return claims, register


def local_module(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def time_modules(folder):
    return (local_module(folder / "time_acceptance.py", "_csi_sm_time_acceptance"),
            local_module(folder / "time_profile.py", "_csi_sm_time_profile"))


def analysis_input_file(onboarding):
    """Use the local current resource and verify its unchanged adopted source."""
    evidence = onboarding / "data/analysis_inputs.npz"
    default = ROOT / "workflows/cevns-pyeft/runs/COHERENT_CsI/CsI2021/time_resolved"
    if onboarding.resolve() != default.resolve():
        return evidence
    adopted = LOCAL_ANALYSIS_DATA / "analysis_inputs.npz"
    if sha(adopted) != sha(evidence):
        raise ValueError("Current time-analysis input differs from its adopted evidence; review resource version")
    return adopted


def time_source(onboarding, profile_module):
    array_path = analysis_input_file(onboarding)
    with np.load(array_path, allow_pickle=False) as data:
        profiles = {name: profile_module.BinnedTimeProfile(name, data["ROOT_time_edges_us"], data[name + "_time_mass"])
                    for name in ("mu", "e", "mub", "ebar")}
    return SimpleNamespace(components=("mu", "e", "mub"), profile=profiles.__getitem__,
        provenance={"raw_sha256": sha(onboarding / "sources/official/snsFlux2D.root"),
                    "cache_sha256": sha(array_path)})


class CheckedSMInteraction:
    """Reuse the previous audit's checked E^2*dSigma/dT quadratic evaluation.

    Every recoil/state is checked against five current native evaluations;
    three determine the polynomial and two independently check it. This is
    restricted to pure SM and constant incident state. It builds no EFT cache.
    Failed checks fall back to the original full energy-array call.
    """
    coefficient_contract = None

    def __init__(self, original):
        self.original = original
        self.statistics = {"checked_calls": 0, "fallback_calls": 0, "max_holdout_relative_error": 0.0}

    def __getattr__(self, name):
        return getattr(self.original, name)

    def dsigma_dT(self, *, target, energy_MeV, recoil_keV, incident_state, parameters):
        energy = np.asarray(energy_MeV)
        arguments = dict(target=target, recoil_keV=recoil_keV, parameters=parameters)
        rho = incident_state.rho
        constant = rho.ndim == 2 or np.array_equal(rho, np.broadcast_to(rho[0], rho.shape))
        if energy.size < 6 or not parameters.include_sm or parameters.wc_triplets or not constant:
            return self.original.dsigma_dT(energy_MeV=energy, incident_state=incident_state, **arguments)
        lo, hi = float(energy.min()), float(energy.max())
        if hi - lo < 1e-8:
            return self.original.dsigma_dT(energy_MeV=energy, incident_state=incident_state, **arguments)
        probes = lo + (hi - lo) * np.array([.10, .31, .52, .73, .94])
        probe_state = IncidentStateBatch(probes, rho if rho.ndim == 2 else rho[0],
            incident_state.particle_kind, incident_state.state_model_id)
        measured = self.original.dsigma_dT(energy_MeV=probes, incident_state=probe_state, **arguments).values_cm2_per_keV
        scale = max(float(np.max(np.abs(measured * probes**2))), 1e-300)
        coefficients = np.polynomial.polynomial.polyfit(probes[[0, 2, 4]] / hi,
            measured[[0, 2, 4]] * probes[[0, 2, 4]]**2 / scale, 2)
        checked = np.polynomial.polynomial.polyval(probes / hi, coefficients) * scale / probes**2
        relative = float(np.max(np.abs(checked - measured)) / max(float(np.max(np.abs(measured))), 1e-300))
        values = np.polynomial.polynomial.polyval(energy / hi, coefficients) * scale / energy**2
        if not np.allclose(checked, measured, rtol=2e-10, atol=2e-12 * float(np.max(np.abs(measured)))) or np.any(values < 0):
            self.statistics["fallback_calls"] += 1
            return self.original.dsigma_dT(energy_MeV=energy, incident_state=incident_state, **arguments)
        self.statistics["checked_calls"] += 1
        self.statistics["max_holdout_relative_error"] = max(self.statistics["max_holdout_relative_error"], relative)
        return DifferentialCrossSection(energy, values, float(recoil_keV), "native_SM_checked_energy_evaluation")

    def describe(self):
        return ModuleDescriptor("interaction", "native_SM_checked_energy_evaluation", capabilities=("slow_elastic",),
            parameters={"original": self.original.describe().as_dict(), "three_fit_two_holdout_probes": True,
                "pure_SM_only": True, "EFT_cache": False})


class ExactSampledGammaResponse:
    """Reuse exact native density values at the common Slow engine's PE nodes.

    This caches only P06 conditional response evaluations, without source,
    cross section, selection, event counts or added interpolation.
    """
    def __init__(self, original, samples):
        self.original = original
        self.samples = np.array(samples)
        self.step = float(self.samples[1] - self.samples[0])
        self.rows = {}
        self.lookup_count = 0

    def density(self, observed, recoil_keV, *, target):
        if np.ndim(observed) == 0:
            index = int(round((float(observed) - self.samples[0]) / self.step))
            if 0 <= index < len(self.samples) and abs(float(observed) - self.samples[index]) < 1e-12:
                key = float(recoil_keV)
                if key not in self.rows:
                    self.rows[key] = self.original.density(self.samples, key, target=target)
                self.lookup_count += 1
                return float(self.rows[key][index])
        return self.original.density(observed, recoil_keV, target=target)

    def describe(self):
        return {**self.original.describe(), "numerical_evaluation": "exact_requested_PE_nodes_reused", "extra_interpolation": False}


def build_model(claims, *, mass_factor=1.0, fluence_factor=1.0, energy_fluence_scope="reference_window"):
    """Supply published Eq.29 spectra to existing explicit-fluence contracts."""
    value = lambda key: claims[key]["value"]
    eta = float(value("C_ETA")) * fluence_factor
    muon_mass = float(value("C_MMU"))
    endpoint = float(value("C_ENDPOINT"))
    line_energy = float(value("C_LINE"))
    support = EnergySupport((0.0, endpoint), physical_domain_MeV=(0.0, endpoint),
        convention_id="2211.11905v2_Eq29_DAR_m_mu_over_2")

    def electron_spectrum(energy):
        e = np.asarray(energy)
        return np.where((e >= 0) & (e <= endpoint), eta * 192 * e**2 / muon_mass**3 * (.5 - e / muon_mass), 0.0)

    def antimuon_spectrum(energy):
        e = np.asarray(energy)
        return np.where((e >= 0) & (e <= endpoint), eta * 64 * e**2 / muon_mass**3 * (.75 - e / muon_mass), 0.0)

    continua = {"mu": lambda e: np.zeros_like(e), "e": electron_spectrum, "mub": antimuon_spectrum}
    components = tuple(CallableFluenceComponent(LEGACY_COMPONENT_IDS[name], "antinu" if name == "mub" else "nu",
        support, continua[name], ConstantSNSState(name),
        (FluenceLine("pion_DAR", line_energy, eta),) if name == "mu" else ()) for name in ("mu", "e", "mub"))
    run = IntegratedRunReference("CsI2021_time_SM_20261107")
    normalization = {"equation": "2211.11905v2 Eq29", "eta_cm^-2": eta, "POT": value("C_POT"),
        "yield_per_flavor_per_POT": value("C_YIELD"), "baseline_m": value("C_L"),
        "fluence_scope": ("reference_window_0_6us_same_numerical_eta" if energy_fluence_scope == "reference_window"
                          else "full_support_same_numerical_eta"), "additional_livetime_factor": False,
        "fluence_scale_for_validation": fluence_factor}
    source = IntegratedFluenceSource(DetectorFluence(components, run.run_id, normalization),
        ModuleDescriptor("source", "csi2021_paper_DAR_nominal", capabilities=("slow_1d", "fixed_state"), parameters=normalization))
    params = CsI2021EfficiencyParams(*value("C_EFF"))
    gamma = value("C_GAMMA")
    observation = CsI2021Observation(
        LegacyComponentAcceptance({identifier: 1.0 for identifier in LEGACY_COMPONENT_IDS.values()}, "before_time_selection"),
        CsIGammaResponse(tuple(value("C_QF")), gamma["a_numerator"], gamma["b_slope"]), CsI2021Efficiency(params))
    response = ROOT / value("C_RESOURCE_BINDING")["path"]
    return ExperimentModel(source, run, csi_target_inventory(float(value("C_MASS")) * mass_factor),
        Li2026LegacyInteraction(response), observation,
        Binning((Axis(observation.axis_name, "PE", np.array(value("C_PE"))),)), "CsI2021_time_SM_paper_inputs_local_RESPONSE")


def calculate(onboarding, legacy_time, numerical, *, verify_root=False, checked_sm=False,
              timing_onset_shift_ns=0., energy_fluence_scope="reference_window", background_mode="raw"):
    from examples.COHERENT_CsI.time_resolved_common.timing_diagnostics import validate_shift, neutron_templates, SCOPES
    shift_us = validate_shift(timing_onset_shift_ns)
    if energy_fluence_scope not in SCOPES: raise ValueError("Unknown fluence scope")
    claims, register = inputs(onboarding)
    acceptance, profile = time_modules(legacy_time)
    source_time = time_source(onboarding, profile)
    if verify_root:
        import uproot
        names = {"mu": "nu_mu", "e": "nu_e", "mub": "anti_nu_mu", "ebar": "anti_nu_e"}
        with uproot.open(onboarding / "sources/official/snsFlux2D.root") as root:
            for name, root_name in names.items():
                values, edges, _ = root["convolved_energy_time_of_" + root_name].to_numpy(flow=False)
                np.testing.assert_array_equal(values.sum(axis=1, dtype=np.float64), source_time.profile(name).bin_masses)
                np.testing.assert_array_equal(edges / 1000.0, source_time.profile(name).edges_us)
    model = build_model(claims, energy_fluence_scope=energy_fluence_scope)
    if checked_sm:
        from dataclasses import replace
        model = replace(model, interaction=CheckedSMInteraction(model.interaction))
        edges = model.binning.axes[0].edges
        samples = np.arange(edges[0], edges[-1] + .5 * numerical.observed_step, numerical.observed_step)
        model = replace(model, observation=replace(model.observation,
            response=ExactSampledGammaResponse(model.observation.response, samples)))
    # The common Slow engine accepts a recoil lower bound; retain the calibration domain.
    for target in model.targets.isotopes:
        maximum = model.interaction.kinematics.maximum_recoil_keV(target, claims["C_ENDPOINT"]["value"])
        if maximum > claims["C_QF_DOMAIN"]["value"][1]:
            raise ValueError("Source exceeds the calibrated upper recoil range")
    started = time.perf_counter()
    prediction = predict(model, parameters=TheoryPoint({}, include_sm=True,
        sin2thetaW=float(claims["C_SIN2_PAPER"]["value"])), numerics=numerical, backend="slow")
    elapsed = time.perf_counter() - started
    components = tuple(LEGACY_COMPONENT_IDS[name] for name in ("mu", "e", "mub"))
    targets = tuple(target.isotope_id for target in model.targets.isotopes)
    energy = np.array([[prediction.components[(component, target)] for component in components] for target in targets])
    time_edges = np.array(claims["C_TIME"]["value"])
    efficiency = acceptance.CsITimeEfficiency(*claims["C_TIME_EFF"]["value"])
    tables = {scope: acceptance.build_time_weights(source_time, time_edges, efficiency=efficiency,
        template_normalization="reference_window", energy_fluence_scope=scope, reference_window_us=[0, 6], shift_us=shift_us)
        for scope in ("reference_window", "full_support")}
    parts = tables[energy_fluence_scope].apply(energy, counts_include_time_acceptance=False)
    full_parts = tables["full_support"].apply(energy, counts_include_time_acceptance=False)
    recoil_data = {}
    for (component, target), yield_ in prediction.diagnostics["recoil_yields"].items():
        recoil_data[target + "_" + component + "_T_keVnr"] = yield_.recoil_keV
        recoil_data[target + "_" + component + "_yield_per_keV_per_nucleus"] = yield_.values_per_keV
    arrays = dict(pe_edges=np.array(claims["C_PE"]["value"]), time_edges_us=time_edges,
        energy_before_time=energy, target_component_counts=parts, signal_counts=parts.sum(axis=(0, 1)),
        full_fluence_target_component_counts=full_parts, full_fluence_signal_counts=full_parts.sum(axis=(0, 1)),
        time_weights=tables[energy_fluence_scope].effective_weights,
        time_reference_fractions=tables[energy_fluence_scope].reference_fractions,
        full_fluence_time_weights=tables["full_support"].effective_weights, **recoil_data)
    with np.load(analysis_input_file(onboarding), allow_pickle=False) as observed:
        for source_key, dest_key in [("C_counts", "C_raw"), ("AC_counts", "AC_raw"), ("SS_counts", "SS_derived")]:
            arrays[dest_key] = observed[source_key]
    neutron = neutron_templates(onboarding / "sources/official", arrays["pe_edges"], time_edges,
        shift_ns=timing_onset_shift_ns, mode=background_mode)
    arrays.update(BRN_template=neutron["BRN"], NIN_template=neutron["NIN"])
    report = {"date": datetime.now(timezone(timedelta(hours=8))).date().isoformat(), "timezone": "Asia/Shanghai", "kind": "unfitted_SM_forward_benchmark",
        "driver_sha256": sha(__file__),
        "source_revision": register["revision"], "source_register_sha256": sha(onboarding / "P00_SOURCE_REGISTER.yaml"),
        "contract_sha256": sha(onboarding / "P03_PHYSICS_CONTRACT.yaml"), "elapsed_s": elapsed,
        "python": platform.python_version(), "numpy": np.__version__, "numeric_settings": asdict(numerical),
        "checked_SM_energy_evaluation": checked_sm,
        "checked_SM_diagnostics": model.interaction.statistics if checked_sm else None,
        "P06_response_evaluation": {"method": "exact_native_values_at_requested_PE_nodes",
            "recoil_rows": len(model.observation.response.rows), "lookups": model.observation.response.lookup_count,
            "no_additional_interpolation": True} if checked_sm else {"method": "native_scalar_evaluation"},
        "normalization": prediction.normalization_record, "model": prediction.model_record,
        "time_contract": dict(tables[energy_fluence_scope].metadata),
        "timing_diagnostic": {"shift_ns": float(timing_onset_shift_ns), "background_mode": background_mode,
            "energy_fluence_scope": energy_fluence_scope, "default_shift_ns": 0,
            "SSB_shifted": False, "BRN_events": float(neutron["BRN"].sum()),
            "NIN_events": float(neutron["NIN"].sum()), "official_onset_verified": False},
        "time_reference_fractions": tables["reference_window"].reference_fractions.tolist(),
        "response_sha256": sha(model.interaction.responses_json),
        "legacy_time_files": {str(legacy_time / name): sha(legacy_time / name) for name in ("time_acceptance.py", "time_profile.py")},
        "SM_total_events": float(arrays["signal_counts"].sum()),
        "full_fluence_SM_total_events": float(arrays["full_fluence_signal_counts"].sum()),
        "per_target_component_events": parts.sum(axis=(2, 3)).tolist(),
        "claim_scope": "Native main-project SM + user-selected local RESPONSE; no nuisance fit or paper-equivalence certification",
        "calibrated_recoil_domain_keVnr": claims["C_QF_DOMAIN"]["value"],
        "lower_recoil_excluded": True, "best_fit_computed": False}
    return arrays, report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--onboarding", type=Path, default=ROOT / "workflows/cevns-pyeft/runs/COHERENT_CsI/CsI2021/time_resolved")
    parser.add_argument("--legacy-time-dir", type=Path, default=LOCAL_TIME, help="Local adopted time/mapping modules; optional explicit compatibility override")
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--n-er", type=int, default=64)
    parser.add_argument("--n-enu", type=int, default=120)
    parser.add_argument("--n-pe-bin", type=int, default=32)
    parser.add_argument("--pe-step", type=float, default=.5)
    parser.add_argument("--verify-root", action="store_true")
    parser.add_argument("--checked-sm", action="store_true", help="Validate the existing SM-only energy evaluation at each recoil/state")
    parser.add_argument("--timing-onset-shift-ns", type=float, default=0., help="Optional source delay, diagnostic only; fixed observer and nominal denominator")
    parser.add_argument("--energy-fluence-scope", choices=["reference_window", "full_support"], default="reference_window")
    parser.add_argument("--background-mode", choices=["raw", "prior_posteff", "bestfit_posteff", "prior_preeff"], default="raw")
    args = parser.parse_args()
    output = args.output_dir.resolve()
    if output.exists():
        parser.error("Output directory already exists; choose a new run/grid directory")
    claims, _ = inputs(args.onboarding)
    numerical = IntegrationSettings(n_er=args.n_er, n_enu=args.n_enu, n_observed_bin=args.n_pe_bin,
        observed_step=args.pe_step, recoil_min_keV=float(claims["C_QF_DOMAIN"]["value"][0]))
    print(json.dumps({"started": True, "grid": asdict(numerical)}, ensure_ascii=False), flush=True)
    arrays, report = calculate(args.onboarding.resolve(), args.legacy_time_dir.resolve(), numerical,
                              verify_root=args.verify_root, checked_sm=args.checked_sm, timing_onset_shift_ns=args.timing_onset_shift_ns,
                              energy_fluence_scope=args.energy_fluence_scope, background_mode=args.background_mode)
    output.mkdir(parents=True)
    np.savez_compressed(output / "prediction.npz", **arrays)
    write_json(output / "report.json", report)
    print(json.dumps({key: report[key] for key in ("SM_total_events", "full_fluence_SM_total_events", "elapsed_s")}), flush=True)


if __name__ == "__main__":
    main()
