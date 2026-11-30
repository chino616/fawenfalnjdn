from __future__ import annotations

"""Dim-6 UV-to-LEFT bridge with dimensionless SMEFT Wilson coefficients.

Conventions
-----------
- UV/SMEFT matching returns dimensionless ``SMEFT_hat`` coefficients.
- Before SMEFT -> LEFT matching, ``SMEFT_hat`` is converted to dimensionful
  ``SMEFT_tilde`` using ``C_tilde = C_hat / LambdaNP**(dim - 4)``.
- The package engine receives dimensionful LEFT ``wc_triplets``.
- The Standard Model contribution is not added here; pass ``include_sm=True``
  to downstream calculation calls when needed.
"""

from collections import OrderedDict
from dataclasses import dataclass, field
import math
import re
from typing import Any, Dict, Mapping, Optional, Tuple

import numpy as np

from common.foundation import constants
from .running import QCDInputs, evolve_left_qcd


ComplexDict = Dict[str, complex]
MediatorParams = Mapping[str, Mapping[str, Any]]
Triplet = Tuple[int, int, str]

SMEFT_BASIS: Tuple[str, ...] = (
    *constants.SMEFT_WCs, "OHBox", "OllMuonDecay", "OdQLLHScalar", "OdQLLHTensor",
)
LEFT_BASIS: Tuple[str, ...] = tuple(constants.LEFT_WCs.keys())
SMEFT_DIMENSIONS: Dict[str, int] = {
    **constants.SMEFT_WC_DIM, "OHBox": 6, "OllMuonDecay": 6,
    "OdQLLHScalar": 7, "OdQLLHTensor": 7,
}
LEFT_DIMENSIONS: Dict[str, int] = dict(constants.LEFT_WC_DIM)

DIRECT_DIM6_SMEFT = ("Olq(1)", "Olq(3)", "Olu", "Old")
LEPTON_MATRIX_SMEFT = frozenset((*DIRECT_DIM6_SMEFT, "OHl(1)", "OHl(3)"))
EW_SHIFT_SMEFT = (
    "OH",
    "OHD",
    "OHW",
    "OHB",
    "OHWB",
    "OHBox",
    "OllMuonDecay",
    "OHl(1)",
    "OHl(3)",
    "OHq(1)",
    "OHq(3)",
    "OHu",
    "OHd",
)
_DIM6_MATCHED = frozenset(DIRECT_DIM6_SMEFT + EW_SHIFT_SMEFT)
DIRECT_DIM6_LEFT = ("C1u(6)", "C1d(6)", "C2u(6)", "C2d(6)")
TRIPLET_RE = re.compile(r"C(\d+)([uds])?\((\d+)\)")


def _positive_scale(name: str, value: float) -> float:
    x = float(value)
    if not math.isfinite(x) or x <= 0.0:
        raise ValueError(f"{name} must be positive, got {value!r}")
    return x


def zero_smeft_hat() -> ComplexDict:
    """Return a zero-filled dimensionless SMEFT coefficient dictionary."""
    return {name: 0.0 + 0.0j for name in SMEFT_BASIS}


def zero_smeft_tilde() -> ComplexDict:
    """Return a zero-filled dimensionful SMEFT coefficient dictionary."""
    return {name: 0.0 + 0.0j for name in SMEFT_BASIS}


def zero_left_tilde() -> ComplexDict:
    """Return a zero-filled dimensionful LEFT coefficient dictionary."""
    return {name: 0.0 + 0.0j for name in LEFT_BASIS}


def nonzero_terms(coeffs: Mapping[str, complex], *, atol: float = 1.0e-18) -> ComplexDict:
    """Return nonzero named coefficients, preserving input order."""
    return {k: complex(v) for k, v in coeffs.items() if abs(complex(v)) > atol}


def smeft_hat_to_tilde(smeft_hat: Mapping[str, complex], *, LambdaNP: float) -> ComplexDict:
    """Convert dimensionless SMEFT coefficients to dimensionful coefficients."""
    lam = _positive_scale("LambdaNP", LambdaNP)
    out = zero_smeft_tilde()
    for op, val in smeft_hat.items():
        if op not in SMEFT_DIMENSIONS:
            raise KeyError(f"Unknown SMEFT operator {op!r}")
        out[op] = complex(val) / lam ** (SMEFT_DIMENSIONS[op] - 4)
    return out


def smeft_tilde_to_hat(smeft_tilde: Mapping[str, complex], *, LambdaNP: float) -> ComplexDict:
    """Convert dimensionful SMEFT coefficients to dimensionless coefficients."""
    lam = _positive_scale("LambdaNP", LambdaNP)
    out = zero_smeft_hat()
    for op, val in smeft_tilde.items():
        if op not in SMEFT_DIMENSIONS:
            raise KeyError(f"Unknown SMEFT operator {op!r}")
        out[op] = complex(val) * lam ** (SMEFT_DIMENSIONS[op] - 4)
    return out


def left_tilde_to_hat(left_tilde: Mapping[str, complex], *, LambdaNP: float) -> ComplexDict:
    """Convert dimensionful LEFT coefficients to dimensionless LEFT coefficients."""
    lam = _positive_scale("LambdaNP", LambdaNP)
    out = zero_left_tilde()
    for op, val in left_tilde.items():
        if op not in LEFT_DIMENSIONS:
            raise KeyError(f"Unknown LEFT operator {op!r}")
        out[op] = complex(val) * lam ** (LEFT_DIMENSIONS[op] - 4)
    return out


def left_hat_to_tilde(left_hat: Mapping[str, complex], *, LambdaNP: float) -> ComplexDict:
    """Convert dimensionless LEFT coefficients to dimensionful LEFT coefficients."""
    lam = _positive_scale("LambdaNP", LambdaNP)
    out = zero_left_tilde()
    for op, val in left_hat.items():
        if op not in LEFT_DIMENSIONS:
            raise KeyError(f"Unknown LEFT operator {op!r}")
        out[op] = complex(val) / lam ** (LEFT_DIMENSIONS[op] - 4)
    return out


@dataclass(frozen=True)
class EWInputs:
    """External electroweak inputs for the dim-6 Appendix-E bridge."""

    LambdaEW: float = float(constants.m_W)
    MZ: float = float(constants.m_Z)
    e_charge: float = float(constants.e_charge)
    sin2thetaW: float = 0.23873
    Znu: complex = 0.0 + 0.0j
    ZuL: complex = 0.0 + 0.0j
    ZuR: complex = 0.0 + 0.0j
    ZdL: complex = 0.0 + 0.0j
    ZdR: complex = 0.0 + 0.0j
    vev: float = (math.sqrt(2.0) * float(constants.G_F)) ** -0.5
    higgs_lambda: float = 125.25**2 / (2.0 * float(constants.vev)**2)
    scheme: str = "fixed_lagrangian"

    def __post_init__(self) -> None:
        for name in ("LambdaEW", "MZ", "e_charge", "vev", "higgs_lambda"):
            _positive_scale(name, getattr(self, name))
        if not 0.0 < self.sin2thetaW < 1.0:
            raise ValueError("sin2thetaW must lie strictly between zero and one")
        if self.scheme not in ("fixed_lagrangian", "alpha_mz_gf"):
            raise ValueError(f"Unknown electroweak input scheme {self.scheme!r}")
        for name in ("Znu", "ZuL", "ZuR", "ZdL", "ZdR"):
            value = complex(getattr(self, name))
            if value.imag or not math.isfinite(value.real):
                raise ValueError(f"{name} must be a finite real vertex shift")

    @property
    def reference_sin2thetaW(self) -> float:
        if self.scheme == "fixed_lagrangian":
            return self.sin2thetaW
        ratio_squared = (self.e_charge * self.vev / self.MZ)**2
        radicand = 1.0 - ratio_squared
        if radicand <= 0.0:
            raise ValueError("Measured electroweak inputs require 0 < e*v/MZ < 1")
        return ratio_squared / (2.0 * (1.0 + math.sqrt(radicand)))

    @property
    def gbarZ(self) -> float:
        return 2.0 * self.MZ / self.vev


@dataclass(frozen=True)
class RunningConfig:
    """Scales for the electroweak threshold and hadronic LEFT output."""

    mu_hi_gev: float = float(constants.m_W)
    mu_lo_gev: float = 1.0
    alpha_s: float = 0.118

    def __post_init__(self):
        _positive_scale("mu_hi_gev", self.mu_hi_gev)
        _positive_scale("mu_lo_gev", self.mu_lo_gev)
        _positive_scale("alpha_s", self.alpha_s)
        if self.mu_hi_gev < self.mu_lo_gev:
            raise ValueError("Expected mu_hi_gev >= mu_lo_gev")


@dataclass(frozen=True)
class Dim6Convention:
    """Tree-level factors in the canonical current conventions of README.md.

    The V2/V4 Higgs factors multiply the Higgs quartic. Overrides are
    provided for comparisons against other normalizations.
    """

    k_S1_quad: complex = 1.0
    k_S1_cubic: complex = 1.0
    k_S4_H: complex = 1.0
    k_S7_H: complex = 0.3333333333333333
    k_S8_H: complex = 1.0
    a_S5_1: complex = 1.0
    a_S5_2: complex = 1.0
    a_S6_1: complex = 2.0
    a_S6_2: complex = 0.0
    k_S5_HD: complex = -2.0
    k_S6_HD: complex = 4.0
    k_V1_HD: complex = -2.0
    k_V2_HD: complex = 1.0
    k_V4_HD: complex = 0.0
    k_V2_H: complex = -2.0
    k_V4_H: complex = -4.0

    @classmethod
    def unit_benchmark(cls) -> "Dim6Convention":
        """Turn on all convention factors with value 1 for plumbing tests."""
        return cls(
            k_S1_quad=1.0,
            k_S1_cubic=1.0,
            k_S4_H=1.0,
            k_S7_H=1.0,
            k_S8_H=1.0,
            a_S5_1=1.0,
            a_S5_2=1.0,
            a_S6_1=1.0,
            a_S6_2=1.0,
            k_S5_HD=1.0,
            k_S6_HD=1.0,
            k_V1_HD=1.0,
            k_V2_HD=1.0,
            k_V4_HD=1.0,
            k_V2_H=1.0,
            k_V4_H=1.0,
        )


@dataclass(frozen=True)
class Dim6UVChainResult:
    smeft_hat: ComplexDict
    smeft_tilde: ComplexDict
    left_at_ew_tilde: ComplexDict
    left_at_hadronic_tilde: ComplexDict
    wc_triplets: Dict[Triplet, complex]
    warnings: Tuple[str, ...] = field(default_factory=tuple)
    notes: Tuple[str, ...] = field(default_factory=tuple)
    mu_ew_gev: float = float(constants.m_W)
    mu_hadronic_gev: float = 1.0
    sin2thetaW: float = 0.23873
    flavor: str = "e"
    flavor_triplets: Mapping[Triplet, tuple[tuple[complex, ...], ...]] = field(default_factory=dict, repr=False)

    def to_theory_point(self, *, include_sm: bool = True):
        """Return the flavor-resolved LEFT point consumed by the rates engine."""
        from common.contracts.parameters import TheoryPoint
        return TheoryPoint(
            wc_triplets=self.flavor_triplets,
            include_sm=include_sm, sin2thetaW=self.sin2thetaW,
        )


def _z(mapping: Mapping[str, Any], key: str, default: complex = 0.0 + 0.0j) -> complex:
    value = complex(mapping.get(key, default))
    if not math.isfinite(value.real) or not math.isfinite(value.imag):
        raise ValueError(f"{key} must be finite")
    return value


def _real(mapping: Mapping[str, Any], key: str) -> float:
    value = _z(mapping, key)
    if value.imag:
        raise ValueError(f"{key} multiplies a Hermitian current and must be real")
    return value.real


def _mass(mapping: Mapping[str, Any], mediator: str) -> float:
    if "M" not in mapping:
        raise KeyError(f"Mediator {mediator} requires mass entry 'M' in GeV")
    return _positive_scale(f"{mediator}.M", float(mapping["M"]))


def _norm2(z: complex) -> complex:
    zc = complex(z)
    return zc.conjugate() * zc


def _add(C: ComplexDict, key: str, value: complex) -> None:
    if key not in C:
        raise KeyError(f"Unknown SMEFT operator {key!r}")
    C[key] += complex(value)


def dim6_uv_parameter_template() -> "OrderedDict[str, Dict[str, Tuple[str, ...]]]":
    """Return expected mediator parameter names."""
    return OrderedDict([
        ("S1", {"outputs": ("OH",), "params": ("M", "CS1H2", "CS13", "DS12H2")}),
        ("S4", {"outputs": ("OH",), "params": ("M", "DS4H3")}),
        ("S5", {"outputs": ("OH", "OHD"), "params": ("M", "CS5H2", "DS52H21", "DS52H22")}),
        ("S6", {"outputs": ("OH", "OHD"), "params": ("M", "CS6H2", "DS62H21", "DS62H22")}),
        ("S7", {"outputs": ("OH",), "params": ("M", "DS7H3")}),
        ("S8", {"outputs": ("OH",), "params": ("M", "DS8H3")}),
        ("S10", {"outputs": ("Olq(1)", "Olq(3)"), "params": ("M", "DS10lQ")}),
        ("S12", {"outputs": ("Old",), "params": ("M", "DS12ld")}),
        ("S13", {"outputs": ("Olu",), "params": ("M", "DS13lu")}),
        ("S14", {"outputs": ("Olq(1)", "Olq(3)"), "params": ("M", "DS14lQ")}),
        ("F1", {"outputs": ("OHl(1)", "OHl(3)"), "params": ("M", "DF1Hl")}),
        ("F2", {"outputs": ("OHl(1)", "OHl(3)"), "params": ("M", "DF2Hl")}),
        ("F5", {"outputs": ("OHl(1)", "OHl(3)"), "params": ("M", "DF5Hl")}),
        ("F6", {"outputs": ("OHl(1)", "OHl(3)"), "params": ("M", "DF6Hl")}),
        ("F8", {"outputs": ("OHq(1)", "OHq(3)"), "params": ("M", "DF8HQ")}),
        ("F9", {"outputs": ("OHq(1)", "OHq(3)"), "params": ("M", "DF9HQ")}),
        ("F10", {"outputs": ("OHd",), "params": ("M", "DF10Hd")}),
        ("F11", {"outputs": ("OHd", "OHu"), "params": ("M", "DF11Hd", "DF11Hu")}),
        ("F12", {"outputs": ("OHu",), "params": ("M", "DF12Hu")}),
        ("F13", {"outputs": ("OHq(1)", "OHq(3)"), "params": ("M", "DF13HQ")}),
        ("F14", {"outputs": ("OHq(1)", "OHq(3)"), "params": ("M", "DF14HQ")}),
        ("V1", {"outputs": ("OHD", "OHl(1)", "OHq(1)", "OHu", "OHd", "Olq(1)", "Olu", "Old"), "params": ("M", "DV1DH", "DV1l2", "DV1Q2", "DV1u2", "DV1d2")}),
        ("V2", {"outputs": ("OH", "OHD"), "params": ("M", "DV2DH2")}),
        ("V4", {"outputs": ("OH", "OHD", "OHl(3)", "OHq(3)", "Olq(3)"), "params": ("M", "DV4DH2", "DV4L2", "DV4Q2")}),
        ("V5", {"outputs": ("Olq(1)", "Olq(3)"), "params": ("M", "DV5lQ")}),
        ("V7", {"outputs": ("Old",), "params": ("M", "DV7ld")}),
        ("V8", {"outputs": ("Olu",), "params": ("M", "DV8lu")}),
        ("V9", {"outputs": ("Olq(1)", "Olq(3)"), "params": ("M", "DV9lQ")}),
    ])


def match_dim6_uv_all_to_smeft_hat(
    params: MediatorParams,
    *,
    LambdaNP: float,
    convention: Optional[Dim6Convention] = None,
    include_bosonic: bool = True,
    higgs_lambda: float = EWInputs().higgs_lambda,
    flavor: str = "e",
) -> ComplexDict:
    """Match tree-level dim-6 UV mediators to dimensionless SMEFT_hat."""
    lam = _positive_scale("LambdaNP", LambdaNP)
    l2 = lam**2
    conv = convention if convention is not None else Dim6Convention()
    C = zero_smeft_hat()
    _positive_scale("higgs_lambda", higgs_lambda)
    if flavor not in ("e", "mu", "tau", "all"):
        raise ValueError(f"Unknown lepton flavor {flavor!r}")
    template = dim6_uv_parameter_template()
    for model, couplings in params.items():
        if model not in template:
            raise KeyError(f"Unknown dim-6 mediator {model!r}")
        unknown = set(couplings) - set(template[model]["params"])
        if unknown:
            raise KeyError(f"{model}: unknown parameters {sorted(unknown)}")
        _mass(couplings, model)

    if include_bosonic and "S1" in params:
        q = params["S1"]
        M = _mass(q, "S1")
        CS1H2 = _real(q, "CS1H2")
        CS13 = _real(q, "CS13")
        DS12H2 = _real(q, "DS12H2")
        _add(C, "OHBox", -0.5 * l2 * CS1H2**2 / M**4)
        _add(C, "OH", l2 * conv.k_S1_quad * CS1H2 * CS1H2 * DS12H2 / M**4)
        _add(C, "OH", l2 * conv.k_S1_cubic * CS1H2 * CS1H2 * CS1H2 * CS13 / M**6)

    if include_bosonic and "S4" in params:
        q = params["S4"]
        M = _mass(q, "S4")
        _add(C, "OH", l2 * conv.k_S4_H * _norm2(_z(q, "DS4H3")) / M**2)

    if include_bosonic and "S5" in params:
        q = params["S5"]
        M = _mass(q, "S5")
        CS5H2 = _real(q, "CS5H2")
        DS52H21 = _real(q, "DS52H21")
        DS52H22 = _real(q, "DS52H22")
        _add(C, "OH", l2 * (CS5H2 * CS5H2 / M**4) * (conv.a_S5_1 * DS52H21 + conv.a_S5_2 * DS52H22 + 4 * higgs_lambda))
        _add(C, "OHBox", 0.5 * l2 * CS5H2**2 / M**4)
        _add(C, "OHD", l2 * conv.k_S5_HD * _norm2(CS5H2) / M**4)

    if include_bosonic and "S6" in params:
        q = params["S6"]
        M = _mass(q, "S6")
        CS6H2 = _z(q, "CS6H2")
        DS62H21 = _real(q, "DS62H21")
        DS62H22 = _real(q, "DS62H22")
        _add(C, "OH", l2 * (_norm2(CS6H2) / M**4) * (conv.a_S6_1 * DS62H21 + conv.a_S6_2 * DS62H22 + 8 * higgs_lambda))
        _add(C, "OHBox", 2.0 * l2 * _norm2(CS6H2) / M**4)
        _add(C, "OHD", l2 * conv.k_S6_HD * _norm2(CS6H2) / M**4)

    if include_bosonic and "S7" in params:
        q = params["S7"]
        M = _mass(q, "S7")
        _add(C, "OH", l2 * conv.k_S7_H * _norm2(_z(q, "DS7H3")) / M**2)

    if include_bosonic and "S8" in params:
        q = params["S8"]
        M = _mass(q, "S8")
        _add(C, "OH", l2 * conv.k_S8_H * _norm2(_z(q, "DS8H3")) / M**2)

    if "S10" in params:
        q = params["S10"]
        M = _mass(q, "S10")
        x = l2 * _norm2(_z(q, "DS10lQ")) / M**2
        _add(C, "Olq(1)", +0.25 * x)
        _add(C, "Olq(3)", -0.25 * x)

    if "S12" in params:
        q = params["S12"]
        M = _mass(q, "S12")
        _add(C, "Old", -0.5 * l2 * _norm2(_z(q, "DS12ld")) / M**2)

    if "S13" in params:
        q = params["S13"]
        M = _mass(q, "S13")
        _add(C, "Olu", -0.5 * l2 * _norm2(_z(q, "DS13lu")) / M**2)

    if "S14" in params:
        q = params["S14"]
        M = _mass(q, "S14")
        x = l2 * _norm2(_z(q, "DS14lQ")) / M**2
        _add(C, "Olq(1)", +0.75 * x)
        _add(C, "Olq(3)", +0.25 * x)

    for name, op1, op3, yname, c1, c3 in (
        ("F1", "OHl(1)", "OHl(3)", "DF1Hl", +0.25, -0.25),
        ("F2", "OHl(1)", "OHl(3)", "DF2Hl", -0.25, -0.25),
        ("F5", "OHl(1)", "OHl(3)", "DF5Hl", +0.75, +0.25),
        ("F6", "OHl(1)", "OHl(3)", "DF6Hl", -0.75, +0.25),
        ("F8", "OHq(1)", "OHq(3)", "DF8HQ", -0.25, -0.25),
        ("F9", "OHq(1)", "OHq(3)", "DF9HQ", +0.25, -0.25),
        ("F13", "OHq(1)", "OHq(3)", "DF13HQ", -0.75, +0.25),
        ("F14", "OHq(1)", "OHq(3)", "DF14HQ", +0.75, +0.25),
    ):
        if name in params:
            q = params[name]
            M = _mass(q, name)
            x = l2 * _norm2(_z(q, yname)) / M**2
            _add(C, op1, c1 * x)
            _add(C, op3, c3 * x)

    if "F10" in params:
        q = params["F10"]
        M = _mass(q, "F10")
        _add(C, "OHd", -0.5 * l2 * _norm2(_z(q, "DF10Hd")) / M**2)

    if "F11" in params:
        q = params["F11"]
        M = _mass(q, "F11")
        _add(C, "OHd", +0.5 * l2 * _norm2(_z(q, "DF11Hd")) / M**2)
        _add(C, "OHu", -0.5 * l2 * _norm2(_z(q, "DF11Hu")) / M**2)

    if "F12" in params:
        q = params["F12"]
        M = _mass(q, "F12")
        _add(C, "OHu", +0.5 * l2 * _norm2(_z(q, "DF12Hu")) / M**2)

    if "V1" in params:
        q = params["V1"]
        M = _mass(q, "V1")
        M2 = M**2
        DV1DH = _real(q, "DV1DH")
        DV1l2 = _real(q, "DV1l2")
        DV1Q2 = _real(q, "DV1Q2")
        DV1u2 = _real(q, "DV1u2")
        DV1d2 = _real(q, "DV1d2")
        if include_bosonic:
            _add(C, "OHBox", -0.5 * l2 * DV1DH**2 / M2)
            _add(C, "OHD", l2 * conv.k_V1_HD * _norm2(DV1DH) / M2)
        _add(C, "OHl(1)", -l2 * DV1DH * DV1l2 / M2)
        _add(C, "OHq(1)", -l2 * DV1DH * DV1Q2 / M2)
        _add(C, "OHu", -l2 * DV1DH * DV1u2 / M2)
        _add(C, "OHd", -l2 * DV1DH * DV1d2 / M2)
        _add(C, "Olq(1)", -l2 * DV1l2 * DV1Q2 / M2)
        _add(C, "Olu", -l2 * DV1l2 * DV1u2 / M2)
        _add(C, "Old", -l2 * DV1l2 * DV1d2 / M2)

    if include_bosonic and "V2" in params:
        q = params["V2"]
        M = _mass(q, "V2")
        x = l2 * _norm2(_z(q, "DV2DH2")) / M**2
        _add(C, "OHBox", -0.5 * x)
        _add(C, "OH", conv.k_V2_H * higgs_lambda * x)
        _add(C, "OHD", conv.k_V2_HD * x)

    if "V4" in params:
        q = params["V4"]
        M = _mass(q, "V4")
        M2 = M**2
        DV4DH2 = _real(q, "DV4DH2")
        DV4L2 = _real(q, "DV4L2")
        DV4Q2 = _real(q, "DV4Q2")
        if include_bosonic:
            x = l2 * _norm2(DV4DH2) / M2
            _add(C, "OHBox", -1.5 * x)
            _add(C, "OH", conv.k_V4_H * higgs_lambda * x)
            _add(C, "OHD", conv.k_V4_HD * x)
        _add(C, "OHl(3)", -l2 * DV4DH2 * DV4L2 / M2)
        _add(C, "OHq(3)", -l2 * DV4DH2 * DV4Q2 / M2)
        _add(C, "Olq(3)", -l2 * DV4L2 * DV4Q2 / M2)
        if flavor == "all":
            _add(C, "OllMuonDecay", -l2 * DV4L2**2 / M2)

    if "V5" in params:
        q = params["V5"]
        M = _mass(q, "V5")
        x = l2 * _norm2(_z(q, "DV5lQ")) / M**2
        _add(C, "Olq(1)", -0.5 * x)
        _add(C, "Olq(3)", -0.5 * x)

    if "V7" in params:
        q = params["V7"]
        M = _mass(q, "V7")
        _add(C, "Old", l2 * _norm2(_z(q, "DV7ld")) / M**2)

    if "V8" in params:
        q = params["V8"]
        M = _mass(q, "V8")
        _add(C, "Olu", l2 * _norm2(_z(q, "DV8lu")) / M**2)

    if "V9" in params:
        q = params["V9"]
        M = _mass(q, "V9")
        x = l2 * _norm2(_z(q, "DV9lQ")) / M**2
        _add(C, "Olq(1)", -1.5 * x)
        _add(C, "Olq(3)", +0.5 * x)

    return C


def _match_neutral_current(coefficients, ew, flavor, *, lepton_weight=1.0, identity=1.0):
    """Return the contact and linear Z-exchange contributions separately."""
    if flavor not in ("e", "mu", "tau", "all"):
        raise ValueError(f"Unknown lepton flavor {flavor!r}")
    v2 = ew.vev**2
    s2 = ew.reference_sin2thetaW
    c2 = 1.0 - s2
    def c(key):
        return coefficients.get(key, 0.0)

    def lepton_current(key):
        value = c(key)
        return value * lepton_weight if np.ndim(value) == 0 else value

    epsilon = v2 * c("OHWB")
    delta_mass = v2 * c("OHD") / 2.0
    if ew.scheme == "fixed_lagrangian":
        delta_vev = 3.0 * v2 * c("OH") / (8.0 * ew.higgs_lambda)
        delta_k_ratio = -2.0 * delta_vev - delta_mass
        delta_s2 = 2.0 * s2 * c2 * v2 * (c("OHB") - c("OHW"))
        delta_s2 += epsilon * math.sqrt(s2 * c2) * (c2 - s2)
    else:
        charged_current = c("OHl(3)")
        if np.ndim(charged_current):
            charged_current = charged_current[0, 0] + charged_current[1, 1]
        else:
            charged_current *= {"e": 1, "mu": 1, "tau": 0, "all": 2}[flavor]
        delta_gf = v2 * (charged_current - c("OllMuonDecay"))
        delta_k_ratio = -delta_gf - delta_mass
        delta_s2 = (-s2 * c2 * delta_k_ratio + epsilon * math.sqrt(s2 * c2)) / (c2 - s2)

    delta_nu = v2 * (lepton_current("OHl(3)") - lepton_current("OHl(1)")) / 2.0
    delta_nu += lepton_weight * ew.Znu
    k0 = 4.0 / v2
    direct, indirect = {}, {}
    for q, charge, isospin, manual_l, manual_r in (
        ("u", 2.0 / 3.0, +1, ew.ZuL, ew.ZuR), ("d", -1.0 / 3.0, -1, ew.ZdL, ew.ZdR),
    ):
        left = lepton_current("Olq(1)") + isospin * lepton_current("Olq(3)")
        right = lepton_current(f"Ol{q}")
        z_r = -charge * s2
        z_l = isospin / 2.0 + z_r
        delta_l = v2 * (isospin * c("OHq(3)") - c("OHq(1)")) / 2.0 - charge * delta_s2 + manual_l
        delta_r = -v2 * c(f"OH{q}") / 2.0 - charge * delta_s2 + manual_r
        left_z = -k0 * (delta_nu * z_l + identity * (delta_l + z_l * delta_k_ratio) / 2.0)
        right_z = -k0 * (delta_nu * z_r + identity * (delta_r + z_r * delta_k_ratio) / 2.0)
        direct[f"C1{q}(6)"] = (right + left) / 2.0
        direct[f"C2{q}(6)"] = (right - left) / 2.0
        indirect[f"C1{q}(6)"] = (right_z + left_z) / 2.0
        indirect[f"C2{q}(6)"] = (right_z - left_z) / 2.0
    return direct, indirect


def match_smeft_tilde_to_left_tilde(
    smeft_tilde: Mapping[str, complex],
    *,
    ew: Optional[EWInputs] = None,
    warn_on_ew_shift: bool = True,
    flavor: str = "e",
) -> ComplexDict:
    """Match dimensionful non-SM neutral-current coefficients at tree level."""
    for key, value in smeft_tilde.items():
        if key not in SMEFT_DIMENSIONS:
            raise KeyError(f"Unknown SMEFT coefficient {key!r}")
        if not math.isfinite(abs(complex(value))):
            raise ValueError(f"{key} must be finite")
        if value and key not in _DIM6_MATCHED:
            raise NotImplementedError(f"No dim-6 neutral-current threshold matching for {key}")
        if complex(value).imag:
            raise ValueError(f"{key} must be real in the flavor-diagonal dim-6 basis")
    ew_inputs = ew if ew is not None else EWInputs()
    direct, indirect = _match_neutral_current(smeft_tilde, ew_inputs, flavor)
    out = zero_left_tilde()
    for key in DIRECT_DIM6_LEFT:
        out[key] = direct[key] + indirect[key]
    return out


def run_left_qcd(left_at_hi_tilde: Mapping[str, complex], *, cfg: Optional[RunningConfig] = None) -> ComplexDict:
    """Return dimensionful LEFT coefficients in the mass-weighted project basis."""
    if cfg is None:
        cfg = RunningConfig()
    unknown = left_at_hi_tilde.keys() - LEFT_DIMENSIONS.keys()
    if unknown:
        raise KeyError(f"Unknown LEFT coefficients {sorted(unknown)}")
    if any(not math.isfinite(abs(complex(value))) for value in left_at_hi_tilde.values()):
        raise ValueError("LEFT coefficients must be finite")
    out = zero_left_tilde()
    active = nonzero_terms(left_at_hi_tilde, atol=0)
    if any(LEFT_DIMENSIONS[key] > 6 for key in active):
        active = evolve_left_qcd(
            active, mu_hi=cfg.mu_hi_gev, mu_lo=cfg.mu_lo_gev,
            qcd=QCDInputs(alpha_s_mz=cfg.alpha_s),
        )
    out.update(active)
    return out


def match_smeft_hat_to_left_tilde(
    smeft_hat: Mapping[str, complex],
    *,
    LambdaNP: float,
    ew: Optional[EWInputs] = None,
    run_cfg: Optional[RunningConfig] = None,
    warn_on_ew_shift: bool = True,
) -> ComplexDict:
    """Convert SMEFT_hat to SMEFT_tilde, match to LEFT_tilde, then run."""
    if ew is not None and run_cfg is None:
        run_cfg = RunningConfig(mu_hi_gev=ew.LambdaEW)
    if ew is not None and run_cfg.mu_hi_gev != ew.LambdaEW:
        raise ValueError("The LEFT running must start at the electroweak matching scale")
    smeft_tilde = smeft_hat_to_tilde(smeft_hat, LambdaNP=LambdaNP)
    left_ew = match_smeft_tilde_to_left_tilde(smeft_tilde, ew=ew, warn_on_ew_shift=warn_on_ew_shift)
    return run_left_qcd(left_ew, cfg=run_cfg)


def match_dim6_uv_hat_to_left_tilde(
    params: MediatorParams,
    *,
    LambdaNP: float,
    convention: Optional[Dim6Convention] = None,
    include_bosonic: bool = True,
    ew: Optional[EWInputs] = None,
    run_cfg: Optional[RunningConfig] = None,
    warn_on_ew_shift: bool = True,
) -> ComplexDict:
    """Run UV -> SMEFT_hat -> LEFT_tilde."""
    return match_dim6_uv_all_to_chain(
        params,
        LambdaNP=LambdaNP,
        convention=convention, include_bosonic=include_bosonic, ew=ew, run_cfg=run_cfg,
    ).left_at_hadronic_tilde


def left_dict_to_triplets(left_tilde: Mapping[str, complex], *, atol: float = 0.0) -> Dict[Triplet, complex]:
    """Convert LEFT names like C1u(6) to LEFT ``(dim, idx, quark)`` keys."""
    if not math.isfinite(atol) or atol < 0:
        raise ValueError("Coefficient cutoff must be finite and nonnegative")
    out: Dict[Triplet, complex] = {}
    for name, value in left_tilde.items():
        if name not in LEFT_DIMENSIONS:
            raise KeyError(f"Unknown LEFT operator {name!r}")
        z = complex(value)
        if abs(z) <= atol:
            continue
        m = TRIPLET_RE.fullmatch(name)
        if not m:
            continue
        idx = int(m.group(1))
        quark = m.group(2) or ""
        dim = int(m.group(3))
        out[(dim, idx, quark)] = z
    return out


def match_dim6_uv_to_left_triplets(
    params: MediatorParams,
    *,
    LambdaNP: float,
    convention: Optional[Dim6Convention] = None,
    include_bosonic: bool = True,
    ew: Optional[EWInputs] = None,
    run_cfg: Optional[RunningConfig] = None,
    atol: float = 0.0,
    warn_on_ew_shift: bool = True,
) -> Dict[Triplet, complex]:
    """Run dim-6 UV matching and return LEFT wc_triplets for the package engine."""
    left_low = match_dim6_uv_hat_to_left_tilde(
        params,
        LambdaNP=LambdaNP,
        convention=convention,
        include_bosonic=include_bosonic,
        ew=ew,
        run_cfg=run_cfg,
        warn_on_ew_shift=warn_on_ew_shift,
    )
    return left_dict_to_triplets(left_low, atol=atol)


def match_dim6_uv_all_to_chain(
    params: MediatorParams,
    *,
    LambdaNP: float,
    convention: Optional[Dim6Convention] = None,
    include_bosonic: bool = True,
    ew: Optional[EWInputs] = None,
    run_cfg: Optional[RunningConfig] = None,
    atol: float = 0.0,
    flavor: str = "e",
) -> Dim6UVChainResult:
    """Run the full UV bridge and keep intermediate dictionaries."""
    ew = ew if ew is not None else EWInputs()
    if run_cfg is None:
        run_cfg = RunningConfig(mu_hi_gev=ew.LambdaEW)
    if run_cfg.mu_hi_gev != ew.LambdaEW:
        raise ValueError("The LEFT running must start at the electroweak matching scale")
    for model, couplings in params.items():
        if _mass(couplings, model) < ew.LambdaEW:
            raise ValueError(f"{model}: mass is below the SMEFT matching domain")
    conv = convention if convention is not None else Dim6Convention()
    smeft_hat = match_dim6_uv_all_to_smeft_hat(
        params,
        LambdaNP=LambdaNP,
        convention=conv,
        include_bosonic=include_bosonic,
        higgs_lambda=ew.higgs_lambda,
        flavor=flavor,
    )
    smeft_tilde = smeft_hat_to_tilde(smeft_hat, LambdaNP=LambdaNP)
    left_ew = match_smeft_tilde_to_left_tilde(smeft_tilde, ew=ew, flavor=flavor)
    left_low = run_left_qcd(left_ew, cfg=run_cfg)
    flavor_triplets = {}
    for index, name in enumerate(("e", "mu", "tau")):
        if flavor in (name, "all"):
            flavor_left = left_low
        else:
            direct, indirect = _match_neutral_current(smeft_tilde, ew, flavor, lepton_weight=0.0)
            flavor_left = {key: direct[key] + indirect[key] for key in DIRECT_DIM6_LEFT}
        for key, value in left_dict_to_triplets(flavor_left, atol=atol).items():
            if value.imag:
                raise ValueError("A flavor-diagonal neutral-current coefficient must be real")
            flavor_triplets.setdefault(key, np.zeros((3, 3), dtype=complex))[index, index] = value
    return Dim6UVChainResult(
        smeft_hat=smeft_hat,
        smeft_tilde=smeft_tilde,
        left_at_ew_tilde=left_ew,
        left_at_hadronic_tilde=left_low,
        wc_triplets=left_dict_to_triplets(left_low, atol=atol),
        warnings=("Custom bosonic matching factors selected.",) if conv != Dim6Convention() else (),
        mu_ew_gev=run_cfg.mu_hi_gev,
        mu_hadronic_gev=run_cfg.mu_lo_gev,
        sin2thetaW=ew.reference_sin2thetaW,
        flavor=flavor,
        flavor_triplets={key: tuple(map(tuple, matrix.tolist())) for key, matrix in flavor_triplets.items()},
        notes=(
            "SMEFT_hat is dimensionless.",
            "SMEFT_tilde and LEFT_tilde are dimensionful in GeV powers.",
            "SM is not added by this bridge; pass include_sm=True to downstream calculation calls.",
        ),
    )


def _close(a: complex, b: complex, *, rtol: float = 1.0e-10, atol: float = 1.0e-18) -> bool:
    return abs(complex(a) - complex(b)) <= atol + rtol * abs(complex(b))


def run_uv_dim6_smoke_checks() -> Dict[str, Any]:
    """Run lightweight checks for the dim-6 bridge and return structured results."""
    checks = []

    def add(name: str, ok: bool, detail: str) -> None:
        checks.append({"name": name, "ok": bool(ok), "detail": detail})

    LambdaNP = 5.0e3
    p_equal = {"S12": {"M": 5.0e3, "DS12ld": 1.0}}
    h_equal = match_dim6_uv_all_to_smeft_hat(p_equal, LambdaNP=LambdaNP)
    t_equal = smeft_hat_to_tilde(h_equal, LambdaNP=LambdaNP)
    add("S12 Old_hat LambdaNP=M", _close(h_equal["Old"], -0.5), f"Old_hat={h_equal['Old']}")
    add("S12 Old_tilde LambdaNP=M", _close(t_equal["Old"], -0.5 / LambdaNP**2), f"Old_tilde={t_equal['Old']}")

    p_unequal = {"S12": {"M": 1.0e4, "DS12ld": 1.0}}
    h_unequal = match_dim6_uv_all_to_smeft_hat(p_unequal, LambdaNP=LambdaNP)
    t_unequal = smeft_hat_to_tilde(h_unequal, LambdaNP=LambdaNP)
    add("S12 Old_hat LambdaNP!=M", _close(h_unequal["Old"], -0.125), f"Old_hat={h_unequal['Old']}")
    add("S12 Old_tilde LambdaNP!=M", _close(t_unequal["Old"], -5.0e-9), f"Old_tilde={t_unequal['Old']}")

    triplets = match_dim6_uv_to_left_triplets(p_equal, LambdaNP=LambdaNP)
    allowed = set()
    for name in LEFT_BASIS:
        m = TRIPLET_RE.fullmatch(name)
        if m:
            allowed.add((int(m.group(3)), int(m.group(1)), m.group(2) or ""))
    add("S12 LEFT sign and chiral normalization",
        _close(triplets.get((6, 1, "d"), 0.0), -1.0e-8)
        and _close(triplets.get((6, 2, "d"), 0.0), -1.0e-8), str(triplets))
    bad = [k for k in triplets if k not in allowed]
    add("triplets valid LEFT triplet keys", not bad, f"triplets={triplets}, bad={bad}")

    return {
        "passed": all(item["ok"] for item in checks),
        "checks": checks,
        "triplets": triplets,
    }


__all__ = [
    "ComplexDict",
    "MediatorParams",
    "Triplet",
    "SMEFT_BASIS",
    "LEFT_BASIS",
    "SMEFT_DIMENSIONS",
    "LEFT_DIMENSIONS",
    "EWInputs",
    "RunningConfig",
    "Dim6Convention",
    "Dim6UVChainResult",
    "zero_smeft_hat",
    "zero_smeft_tilde",
    "zero_left_tilde",
    "nonzero_terms",
    "smeft_hat_to_tilde",
    "smeft_tilde_to_hat",
    "left_tilde_to_hat",
    "left_hat_to_tilde",
    "dim6_uv_parameter_template",
    "match_dim6_uv_all_to_smeft_hat",
    "match_smeft_tilde_to_left_tilde",
    "match_smeft_hat_to_left_tilde",
    "match_dim6_uv_hat_to_left_tilde",
    "left_dict_to_triplets",
    "match_dim6_uv_to_left_triplets",
    "match_dim6_uv_all_to_chain",
    "run_left_qcd",
    "run_uv_dim6_smoke_checks",
]


if __name__ == "__main__":
    result = run_uv_dim6_smoke_checks()
    for item in result["checks"]:
        status = "PASS" if item["ok"] else "FAIL"
        print(f"{status}: {item['name']} - {item['detail']}")
    raise SystemExit(0 if result["passed"] else 1)

