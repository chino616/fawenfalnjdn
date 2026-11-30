"""Bind this checkout's registered forward inputs to comparison objectives."""
from pathlib import Path
from types import SimpleNamespace

import numpy as np

from group_statistics import ROOT, GroupedPlane
from cutoff_paths import read, sha
from forward22 import KEYS, flavor_tensor
from inference import Gaussian
from model_adapters import BASIS, Ground, GroundObjective, SOLAR_SAMPLES, SolarObjective
from models import LEVELS, SolarNSIPlane, TerrestrialPlane
from prediction_routes import SolarRoute
from run_full22 import PolynomialRoute

INPUTS = ROOT / "data/benchmarks/paper2601_figures"
GROUND = ("CONUS_plus", "CsI2021_9PE", "Ar2020_average")
SAMPLES = (*GROUND, *SOLAR_SAMPLES)
VECTORS = ((6, 1, "u"), (6, 1, "d"))
YIELDS = ROOT / "data/benchmarks/solar_b8_nsi_2601_19883/fitted_yields.json"
PROPAGATION_CARD = ROOT / "extensions/snudd/snudd.input.json"


def verify_inputs(directory):
    directory = Path(directory).resolve()
    manifest_path = directory / "INPUT_MANIFEST.json"
    manifest = read(manifest_path)
    if manifest["schema"] != "paper2601_figures_forward/1":
        raise ValueError("Unsupported forward input manifest")
    checked = {directory / path: item["sha256"] for path, item in manifest["files"].items()}
    checked.update({ROOT / path: digest for path, digest in manifest["current_resources_sha256"].items()})
    for path, digest in checked.items():
        if sha(path) != digest:
            raise ValueError(f"Adopted input fingerprint changed: {path}")
    producer = read(directory / "SNUDD_PRODUCER_CARD.json")
    producer["producer_files"] = {
        path.replace("extensions/solar_rho_snudd/", "extensions/snudd/"): digest
        for path, digest in producer["producer_files"].items()
    }
    if producer != read(PROPAGATION_CARD):
        raise ValueError("Solar propagation card differs from the producer's physics inputs")
    checked[manifest_path] = sha(manifest_path)
    checked[PROPAGATION_CARD] = sha(PROPAGATION_CARD)
    return {str(path): digest for path, digest in checked.items()}


def array(path, key, shape):
    with np.load(path, allow_pickle=False) as package:
        if list(package["basis_keys"]) != [str(key) for key in KEYS]:
            raise ValueError(f"LEFT operator axis mismatch: {path}")
        values = package[key]
    if values.shape != shape or not np.isfinite(values).all():
        raise ValueError(f"Invalid forward array {path}, expected shape {shape}")
    return values


class FigureModels:
    """One adapter per observed sample, with shared solar propagation inputs."""

    def __init__(self, directory=INPUTS):
        self.sources = verify_inputs(directory)
        records = read(directory / "OBSERVATIONS.json")
        ground = {label: {} for label in ("baseline", "refined")}
        for name in GROUND:
            row = records["ground"][name]
            channel = Gaussian(row["observed"], row["sigma"], row["sigma_alpha"],
                               row["background"], row["sigma_beta"])
            flavors = ["e", "mu", "tau"]
            rhos = np.array([np.diag(np.eye(3)[flavors.index(f)]) for f in row["source_flavors"]])
            targets = {"CONUS_plus": 5, "CsI2021_9PE": 2, "Ar2020_average": 1}[name]
            for label in ground:
                path = directory / f"{name}_{label}.npz"
                full = array(path, "full_kernel", (targets, len(rhos), 8, len(KEYS), len(KEYS), len(channel.observed)))
                ground[label][name] = Ground(name, full, rhos, channel, row["sin2thetaW"], KEYS)
            anchor = ground["baseline"][name]
            sm = anchor.predict()
            np.testing.assert_allclose(sm, row["signal"], rtol=2e-8, atol=2e-7)
            np.testing.assert_allclose(channel.profile(sm)[0], row["chi2"], rtol=5e-8, atol=2e-7)
        self.ground = ground
        indices = [KEYS.index(key) for key in BASIS]
        self.vector_ground = {
            name: Ground(name, np.take(np.take(route.full, indices, axis=3), indices, axis=4),
                         route.rhos, route.channel, route.angle)
            for name, route in ground["refined"].items()
        }

        self.solar = SolarRoute(directory, expected_sm=records["solar_sm_events"],
                                source_card=directory / "SNUDD_PRODUCER_CARD.json")
        yields = read(YIELDS)["samples"]
        channels = [Gaussian([yields[s]["D"]], [yields[s]["sigma_stat"]], yields[s]["pull_sigma"])
                    for s in SOLAR_SAMPLES]
        self.fixed_solar = {}
        for resolution in ground:
            path = directory / f"Solar_{resolution}.npz"
            values = array(path, "polynomial", (len(SOLAR_SAMPLES), len(KEYS), 3))
            self.fixed_solar[resolution] = {
                sample: PolynomialRoute(sample, values[i], channels[i])
                for i, sample in enumerate(SOLAR_SAMPLES)
            }
        self.solar_axis = SimpleNamespace(
            source=self.solar.source, sm=self.solar.SM, weights=self.solar.weights, channels=channels,
            templates=self.solar.templates[:, 0] + self.solar.tail_efficiency * self.solar.templates[:, 1],
            signals=self._solar_axis_signal,
        )

    def _solar_axis_signal(self, x, quark):
        # x = C_hat/(sqrt(2)*G_F), with epsilon = -x by Eq. (95).
        return self.solar.ee_signals(-np.asarray(x), f"epsilon_ee_{quark}V")

    def plane(self, group):
        ground = [self.vector_ground[name] for name in group.members if name in self.vector_ground]
        indices = [SOLAR_SAMPLES.index(name) for name in group.members if name in SOLAR_SAMPLES]
        planes = []
        if ground:
            planes.append(TerrestrialPlane(group.id, ground, "ee"))
        if indices:
            plane = SolarNSIPlane(self.solar, group.id, indices=indices)
            level = float(plane.cost(plane.reference)) + LEVELS["90percent"] + .1
            plane.domain = plane.make_domain(level, tight=True)
            planes.append(plane)
        return planes[0] if len(planes) == 1 else GroupedPlane(group.id, planes)

    def cutoff(self, group, key, resolution):
        ground = self.ground[resolution]
        objectives = []
        if key in VECTORS:
            routes = [ground[name] for name in group.members if name in ground]
            indices = [SOLAR_SAMPLES.index(name) for name in group.members if name in SOLAR_SAMPLES]
            if routes:
                objectives.append(GroundObjective(routes, key))
            if indices:
                objectives.append(SolarObjective(self.solar_axis, indices, key[2]))
            treatment = "pointwise_ee_propagation" if indices else "ground_full_basis"
        else:
            routes = {**ground, **self.fixed_solar[resolution]}
            objectives.append(GroundObjective([routes[name] for name in group.members], key, flavor=flavor_tensor(key)))
            treatment = ("fixed_SM_solar_state_control" if any(s in SOLAR_SAMPLES for s in group.members)
                         else "ground_full_basis")
        return objectives, treatment
