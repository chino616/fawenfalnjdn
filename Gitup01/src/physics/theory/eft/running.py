"""Leading-log QCD evolution for the CEvNS operator blocks of arXiv:2601.19883v2."""

from dataclasses import dataclass
from math import exp, expm1, isfinite, log, pi

from common.foundation import constants


CF = 4.0 / 3.0
SMEFT_DIPOLES = ("OuB", "OuW", "OdB", "OdW")
SMEFT_DERIVATIVES = ("Ol2q2D2(2)", "Ol2q2D2(4)", "Ol2u2D2(2)", "Ol2d2D2(2)")
LEFT_GLUON_DIM8 = frozenset(
    ("C9(8)", *(f"C{i}{q}(8)" for i in (3, 4, 7, 8) for q in ("u", "d")))
)


@dataclass(frozen=True)
class QCDInputs:
    """LO continuous alpha_s at charm, bottom and the common top/EW threshold."""

    alpha_s_mz: float = 0.118
    m_z: float = float(constants.m_Z)
    m_b: float = 4.18
    m_c: float = 1.27
    top_matching_scale: float = 160.0

    def __post_init__(self):
        values = (self.alpha_s_mz, self.m_z, self.m_c, self.m_b, self.top_matching_scale)
        if not all(isfinite(value) and value > 0.0 for value in values):
            raise ValueError("QCD inputs must be finite and positive")
        if not self.m_c < self.m_b < self.m_z < self.top_matching_scale:
            raise ValueError("Expected m_c < m_b < m_Z < top matching scale")

    def _segments(self, start, stop):
        if not all(isfinite(scale) and scale > 0.0 for scale in (start, stop)):
            raise ValueError("QCD scales must be finite and positive")
        low, high = sorted((start, stop))
        thresholds = (self.m_c, self.m_b, self.top_matching_scale)
        edges = [start, *sorted(
            (m for m in thresholds if low < m < high), reverse=start > stop
        ), stop]
        return (
            (a, b, 11.0 - (2.0 / 3.0) * (3 + sum((a + b) / 2 >= m for m in thresholds)))
            for a, b in zip(edges, edges[1:])
        )

    @staticmethod
    def _next_alpha(alpha, start, stop, beta0):
        inverse = 1.0 / alpha + beta0 / (2.0 * pi) * log(stop / start)
        if inverse <= 0.0:
            raise ValueError("LO alpha_s has reached its pole")
        return 1.0 / inverse

    def alpha_s(self, scale):
        alpha = self.alpha_s_mz
        for start, stop, beta0 in self._segments(self.m_z, scale):
            alpha = self._next_alpha(alpha, start, stop, beta0)
        return alpha

    def evolution_time(self, mu_hi, mu_lo):
        """Integral of alpha_s/(4*pi) d ln(mu) across the specified thresholds."""
        if mu_hi < mu_lo:
            raise ValueError("Expected mu_hi >= mu_lo")
        alpha = self.alpha_s(mu_hi)
        time = 0.0
        for start, stop, beta0 in self._segments(mu_hi, mu_lo):
            next_alpha = self._next_alpha(alpha, start, stop, beta0)
            time -= log(next_alpha / alpha) / (2.0 * beta0)
            alpha = next_alpha
        return time


def run_smeft_qcd(coefficients, *, mu_hi, mu_lo, qcd=None):
    """Evolve the dimensionful SMEFT blocks of Eqs. (98)–(102).

    The starting dLQLH pair must be expressed in the basis of Eq. (100).
    Values can be scalars or NumPy arrays with the same flavor indices.
    """
    if qcd is None:
        qcd = QCDInputs()
    if mu_lo < qcd.top_matching_scale:
        raise ValueError("SMEFT evolution must stop at or above the common top/EW threshold")
    time = CF * qcd.evolution_time(mu_hi, mu_lo)
    out = dict(coefficients)
    for operators, gamma in ((SMEFT_DIPOLES, 2.0), (SMEFT_DERIVATIVES, 4.0 / 3.0)):
        for op in operators:
            if op in out:
                out[op] = exp(gamma * time) * out[op]
    first, second = "OdLQLH1", "OdLQLH2"
    scalar_factor = exp(-6.0 * time)
    if "OQuLLH" in out:
        out["OQuLLH"] = scalar_factor * out["OQuLLH"]
    if "OdQLLHScalar" in out:
        out["OdQLLHScalar"] = scalar_factor * out["OdQLLHScalar"]
    if "OdQLLHTensor" in out:
        out["OdQLLHTensor"] = exp(2.0 * time) * out["OdQLLHTensor"]
    if first in out or second in out:
        out[second] = scalar_factor * (out.get(second, 0.0) + 4.0 * time * out.get(first, 0.0))
        if first in out:
            out[first] = scalar_factor * out[first]
    return out


def evolve_left_qcd(coefficients, *, mu_hi, mu_lo, qcd=None, mass_weighted=True):
    """Run the LEFT blocks of Eqs. (13)–(16) at leading log.

    With mass_weighted=True, the LNV S/P/T operators include m_q(mu).
    Otherwise coefficients multiply the quark bilinears without the masses.
    Coefficients are passed through for operators outside these QCD blocks.
    """
    if qcd is None:
        qcd = QCDInputs()
    if mu_hi > qcd.top_matching_scale:
        raise ValueError("LEFT evolution must start at or below the common top/EW threshold")
    time = CF * qcd.evolution_time(mu_hi, mu_lo)
    out = dict(coefficients)
    if time == 0.0:
        return out
    growth = expm1(-8.0 / 3.0 * time)
    anomalous_dimensions = (2.0, 2.0, 8.0, 0.0, 0.0) if mass_weighted else (2.0, 2.0, 2.0, -6.0, -6.0)
    for quark in ("u", "d"):
        for i, gamma in enumerate(anomalous_dimensions, start=1):
            op = f"C{i}{quark}(7)"
            if op in out:
                out[op] = exp(gamma * time) * out[op]
        for i in (1, 2):
            source, target = f"C{i}{quark}(8)", f"C{i + 4}{quark}(8)"
            if source in out:
                initial = out[source]
                out[source] = (1.0 + growth) * initial
                out[target] = out.get(target, 0.0) - 0.5 * growth * initial
    return out
