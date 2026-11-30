"""Translate legacy scalar inputs to explicitly chosen Li2026 matrices."""
from math import isfinite
import re

from analysis.kernels.basis import li2026_left_basis_current
from physics.theory.li2026.flavor import FLAVOR_ORDER, flavor_projector, identity_flavor_matrix, zero_flavor_matrix
from physics.theory.li2026.operators import get_operator_spec, validate_operator_coefficient


FLAVOR_MODES = ("all", "e", "mu", "mub", "e->mu", "e->tau", "mu->e")
FAST_WILSON_HANDOFF = "fast_scan_pending_wilson"
C10_MODES = {"paper": "legacy_equal_light_quark_mass", "flavor": "quark_mass_resolved"}


def operator_label(key):
    dim, number, quark = key
    return f"C({dim},{number})" + (f"_{quark}" if quark else "")


def parse_coefficients(text, catalogue=None):
    if catalogue is None:
        catalogue = {}
        for item in li2026_left_basis_current():
            for label in (item.name, item.label, operator_label(item.triplet), get_operator_spec(item.triplet).name):
                catalogue[label] = item.triplet
    coefficients = {}
    for number, raw in enumerate(text.splitlines(), 1):
        line = raw.partition("#")[0].strip()
        if not line:
            continue
        fields = re.split("[=:]", line, maxsplit=1)
        if len(fields) != 2 or fields[0].strip() not in catalogue:
            raise ValueError(f"Line {number}: expected a known operator followed by '=' and its coefficient")
        key = catalogue[fields[0].strip()]
        if key in coefficients:
            raise ValueError(f"Line {number}: duplicate operator {fields[0].strip()}")
        value = complex(fields[1].strip().lower().replace("i", "j"))
        if not isfinite(value.real) or not isfinite(value.imag):
            raise ValueError(f"Line {number}: the coefficient must be finite")
        coefficients[key] = value
    return coefficients


def wilson_matrices(coefficients, mode):
    """Use a diagonal projector or one explicit initial-to-final transition."""
    if mode == "all":
        shape = identity_flavor_matrix()
    elif "->" in mode:
        initial, final = mode.split("->")
        shape = zero_flavor_matrix()
        shape[FLAVOR_ORDER.index(final), FLAVOR_ORDER.index(initial)] = 1
    else:
        shape = flavor_projector("mu" if mode == "mub" else mode)
    matrices = {}
    for key, value in coefficients.items():
        if value == 0:
            continue
        if get_operator_spec(key).lepton_number == "LNV" and "->" not in mode:
            raise ValueError(f"{operator_label(key)} requires an explicit LNV transition, such as e->mu")
        matrices[key] = validate_operator_coefficient(key, value * shape)
    return matrices
