"""Run dimensionful SMEFT boundaries through the CEvNS electroweak threshold."""

from dataclasses import dataclass
from math import exp, isfinite, pi, sqrt

import numpy as np

from common.contracts.parameters import TheoryPoint
from physics.theory.li2026.flavor import FLAVOR_ORDER, as_flavor_matrix, flavor_projector, identity_flavor_matrix
from physics.theory.li2026.operators import get_operator_spec, validate_operator_coefficient
from .running import CF, LEFT_GLUON_DIM8, QCDInputs, SMEFT_DERIVATIVES, evolve_left_qcd, run_smeft_qcd
from .uv_dim6 import EWInputs, LEPTON_MATRIX_SMEFT, LEFT_DIMENSIONS, SMEFT_DIMENSIONS, _DIM6_MATCHED
from .uv_dim6 import _match_neutral_current, left_dict_to_triplets, match_dim6_uv_all_to_smeft_hat, smeft_hat_to_tilde


@dataclass(frozen=True)
class MatchingRunResult:
    """Wilson matrices at the matching and hadronic scales, in GeV powers."""

    smeft_at_ew: dict
    left_at_ew: dict
    left_at_hadronic: dict
    mu_ew: float
    mu_hadronic: float
    sin2thetaW: float
    unevolved_gluonic_dim8: tuple[str, ...]

    def to_theory_point(self, *, include_sm=True):
        triplets = {}
        for name, matrix in self.left_at_hadronic.items():
            if not np.any(matrix):
                continue
            key = next(iter(left_dict_to_triplets({name: 1.0})))
            get_operator_spec(key)
            triplets[key] = validate_operator_coefficient(key, matrix, atol=0.0)
        return TheoryPoint(
            wc_triplets=triplets, include_sm=include_sm, sin2thetaW=self.sin2thetaW,
        )


def _add(wilsons, name, coefficient):
    if np.any(coefficient):
        wilsons[name] = wilsons.get(name, 0.0) + coefficient


def _matrix(value, name, projector):
    if np.ndim(value) == 0:
        return complex(value) * projector
    return as_flavor_matrix(value, name=name)


def _match_known_threshold(smeft, ew, flavor, qcd, light_quark_masses):
    left = {}
    known = _DIM6_MATCHED.union(
        SMEFT_DERIVATIVES, ("OQuLLH", "OdQLLHScalar", "OdQLLHTensor", "OLHB", "OLHW"),
    )
    dim6 = {key: value for key, value in smeft.items() if key in _DIM6_MATCHED}
    identity = identity_flavor_matrix()
    projector = identity if flavor == "all" else flavor_projector(flavor)
    direct, indirect = _match_neutral_current(dim6, ew, flavor, lepton_weight=projector, identity=identity)
    for key, value in direct.items():
        _add(left, key, value + indirect[key])

    def c(key):
        return _matrix(smeft.get(key, 0.0), key, projector)

    singlet, triplet = c("Ol2q2D2(2)"), c("Ol2q2D2(4)")
    # Same derivative convention on both sides. Project the chirality of
    # the quark current before combining the two derivative contractions.
    for quark, sign in (("u", +1), ("d", -1)):
        left_current = singlet + sign * triplet
        right_current = c(f"Ol2{quark}2D2(2)")
        _add(left, f"C1{quark}(8)", (left_current + right_current) / 2.0)
        _add(left, f"C2{quark}(8)", (right_current - left_current) / 2.0)

    if any(key in smeft for key in ("OQuLLH", "OdQLLHScalar", "OdQLLHTensor")):
        mass_factor = exp(6.0 * CF * qcd.evolution_time(ew.LambdaEW, 2.0))
        # Ordered flavor pairs without an additional symmetry factor.
        # The up-quark bilinear contains P_R, while the down-quark scalar
        # of the explicit dQLLH basis contains -P_L from epsilon[2,1].
        for q, key, sign, mass_2gev in zip(
            ("u", "d"), ("OQuLLH", "OdQLLHScalar"), (+1, -1), light_quark_masses,
        ):
            flavor_c = c(key)
            symmetric = (flavor_c + flavor_c.T) / 2.0
            scalar = ew.vev * symmetric / (2.0 * sqrt(2.0) * mass_2gev * mass_factor)
            _add(left, f"C4{q}(7)", sign * scalar)
            _add(left, f"C5{q}(7)", scalar)
        tensor = c("OdQLLHTensor")
        antisymmetric = (tensor - tensor.T) / 2.0
        # Only the quark tensor with the same chirality as the neutrino
        # tensor survives their Lorentz contraction.
        _add(left, "C3d(7)", -ew.vev * antisymmetric / (sqrt(2.0) * light_quark_masses[1] * mass_factor))
    if "OLHB" in smeft or "OLHW" in smeft:
        # g1*epsilon*epsilon B and g2*epsilon*(epsilon*tau) W.
        # The neutral tau^3 insertion has the opposite sign to B.
        dipole = c("OLHB") - c("OLHW")
        antisymmetric = (dipole - dipole.T) / 2.0
        _add(left, "C1(5)", 4.0 * pi**2 * ew.vev**2 * antisymmetric)

    return left, {key: value for key, value in smeft.items() if key not in known}


def match_and_run_smeft(
    boundaries,
    *,
    ew=None,
    qcd=None,
    mu_hadronic=2.0,
    flavor="e",
    up_quark_mass_2gev=2.16e-3,
    down_quark_mass_2gev=4.67e-3,
    match_remaining=None,
):
    """Run the sum of independently matched (mu, SMEFT coefficients) boundaries.

    For a multi-mediator diagram, provide one boundary with its joint matching
    coefficient. The optional match_remaining callback consumes operators
    requiring an explicit EW basis conversion. It receives their evolved
    coefficient name, value and EWInputs for each operator, and returns
    dimensionful LEFT coefficients from that operator.
    Its LEFT values use the project operator normalization, including running
    quark masses in the LNV scalar, pseudoscalar and tensor operators.
    """
    if qcd is None:
        qcd = QCDInputs()
    if ew is None:
        ew = EWInputs(LambdaEW=qcd.top_matching_scale)
    if ew.LambdaEW != qcd.top_matching_scale:
        raise ValueError("Use a common top/electroweak threshold for the SMEFT and LEFT")
    if not isfinite(mu_hadronic) or not 0.0 < mu_hadronic <= ew.LambdaEW:
        raise ValueError("Expected 0 < mu_hadronic <= mu_EW")
    light_quark_masses = (up_quark_mass_2gev, down_quark_mass_2gev)
    if not all(isfinite(mass) and mass > 0.0 for mass in light_quark_masses):
        raise ValueError("The MS-bar light-quark masses at 2 GeV must be finite and positive")
    if flavor not in (*FLAVOR_ORDER, "all"):
        raise ValueError(f"Unknown lepton flavor {flavor!r}")
    projector = identity_flavor_matrix() if flavor == "all" else flavor_projector(flavor)
    smeft = {}
    for scale, coefficients in boundaries:
        if not isfinite(scale) or scale < ew.LambdaEW:
            raise ValueError("Each UV matching scale must be at or above mu_EW")
        active = {}
        for key, value in coefficients.items():
            if key not in SMEFT_DIMENSIONS:
                raise KeyError(f"Unknown SMEFT coefficient {key!r}")
            value = np.asarray(value, dtype=complex)
            if value.ndim:
                if key in _DIM6_MATCHED and key not in LEPTON_MATRIX_SMEFT:
                    raise ValueError(f"{key}: supply a scalar for a flavor-universal electroweak shift")
                value = as_flavor_matrix(value, name=key)
                if (key in LEPTON_MATRIX_SMEFT or SMEFT_DIMENSIONS[key] == 8) and not np.allclose(
                    value, value.conj().T, atol=0, rtol=1e-12,
                ):
                    raise ValueError(f"{key} requires a Hermitian flavor matrix")
            else:
                value = complex(value)
                if not isfinite(abs(value)):
                    raise ValueError(f"{key} must be finite")
                if (key in _DIM6_MATCHED or key in SMEFT_DERIVATIVES) and value.imag:
                    raise ValueError(f"{key} must be real for a flavor-diagonal current")
                if key in ("OLHB", "OLHW", "OdQLLHTensor") and value:
                    raise ValueError(f"{key} needs a flavor matrix for an antisymmetric transition")
            _add(active, key, value)
        for key, value in run_smeft_qcd(
            active, mu_hi=scale, mu_lo=ew.LambdaEW, qcd=qcd,
        ).items():
            if key in LEPTON_MATRIX_SMEFT and np.ndim(value) == 0:
                value = value * projector
            if key in SMEFT_DERIVATIVES or key in ("OQuLLH", "OdQLLHScalar"):
                value = _matrix(value, key, projector)
            _add(smeft, key, value)
    smeft = {key: value for key, value in smeft.items() if np.any(value)}
    left, remaining = _match_known_threshold(smeft, ew, flavor, qcd, light_quark_masses)
    if remaining:
        if match_remaining is None:
            raise NotImplementedError(f"EW basis matching required for {', '.join(sorted(remaining))}")
        for source, coefficient in remaining.items():
            for key, value in match_remaining(source, coefficient, ew).items():
                if key not in LEFT_DIMENSIONS:
                    raise KeyError(f"Unknown LEFT coefficient {key!r}")
                _add(left, key, as_flavor_matrix(value, name=key))
    hadronic = evolve_left_qcd(left, mu_hi=ew.LambdaEW, mu_lo=mu_hadronic, qcd=qcd)
    return MatchingRunResult(
        smeft, left, hadronic, ew.LambdaEW, mu_hadronic, ew.reference_sin2thetaW,
        tuple(sorted(key for key in LEFT_GLUON_DIM8.intersection(hadronic) if np.any(hadronic[key]))),
    )


def match_and_run_uv(
    mediators, *, extra_boundaries=(), ew=None, qcd=None, flavor="e", **run_options,
):
    """Match supported UV currents at their masses and compose SMEFT boundaries.

    T1 accepts the single right-handed up-quark contribution of Eq. (113),
    with gT1l2 and gT1u2 in inverse GeV.
    """
    if qcd is None:
        qcd = QCDInputs()
    if ew is None:
        ew = EWInputs(LambdaEW=qcd.top_matching_scale)
    boundaries = list(extra_boundaries)
    for name, parameters in mediators.items():
        mass = float(parameters["M"])
        if name == "T1":
            if parameters.keys() - {"M", "gT1l2", "gT1u2"}:
                raise KeyError("T1 supports the gT1l2*gT1u2 channel of Eq. (113)")
            left = float(parameters.get("gT1l2", 0.0))
            right = float(parameters.get("gT1u2", 0.0))
            if not isfinite(mass) or mass < ew.LambdaEW:
                raise ValueError("T1 must be at or above the common electroweak threshold")
            boundaries.append((mass, {"Ol2u2D2(2)": left * right / mass**2}))
            continue
        hat = match_dim6_uv_all_to_smeft_hat(
            {name: parameters}, LambdaNP=mass, higgs_lambda=ew.higgs_lambda, flavor=flavor,
        )
        boundaries.append((mass, smeft_hat_to_tilde(hat, LambdaNP=mass)))
    return match_and_run_smeft(boundaries, ew=ew, qcd=qcd, flavor=flavor, **run_options)
