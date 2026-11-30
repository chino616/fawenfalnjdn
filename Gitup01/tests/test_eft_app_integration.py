"""Contracts introduced by the EFT and optional Streamlit integration."""
import numpy as np
import pytest

from analysis.statistics.cutoffs import cutoff_band
from analysis.statistics.uv_scan import scan_uv
from extensions.streamlit_app.adapters.kernels import build_kernel, predict, read_kernel, save_kernel
from extensions.streamlit_app.adapters import statistics
from extensions.streamlit_app.adapters.statistics import _likelihood, make_objective
from extensions.streamlit_app.adapters.wilson import parse_coefficients, wilson_matrices
from experiments.loader import load_experiment
from experiments.runtime import evaluate_experiment, predict_experiment
from physics.sources.sns import LEGACY_COMPONENT_IDS
from physics.theory.eft import match_and_run_uv, uv_dim6
from physics.theory.eft.matching import match_and_run_smeft
from physics.theory.eft.running import CF, QCDInputs, evolve_left_qcd, run_smeft_qcd
from physics.theory.li2026.left_to_ci import left_to_ci
from physics.theory.li2026.operators import validate_operator_coefficient


def test_uv_dim6_matches_scales_and_electroweak_vertices():
    assert uv_dim6.run_uv_dim6_smoke_checks()["passed"]
    uv = {"S12": {"M": 5_000, "DS12ld": 1j}}
    result = uv_dim6.match_dim6_uv_all_to_chain(uv, LambdaNP=5_000)
    assert result.smeft_hat["Old"] == -0.5
    assert result.smeft_tilde["Old"] == pytest.approx(-2e-8)
    expected = {(6, 1, "d"): -1e-8, (6, 2, "d"): -1e-8}
    assert result.wc_triplets == pytest.approx(expected, rel=1e-12, abs=0)
    assert uv_dim6.match_dim6_uv_all_to_chain(uv, LambdaNP=1_000).wc_triplets == pytest.approx(
        expected, rel=1e-12, abs=0
    )
    np.testing.assert_array_equal(result.to_theory_point().wc_triplets[(6, 1, "d")], np.diag([-1e-8, 0, 0]))

    shifts = uv_dim6.match_dim6_uv_all_to_chain({"F1": {"M": 5_000, "DF1Hl": 1}}, LambdaNP=5_000)
    assert shifts.smeft_hat["OHl(1)"] == 0.25
    assert shifts.smeft_hat["OHl(3)"] == -0.25
    assert shifts.wc_triplets[(6, 1, "u")] == pytest.approx(3.633866666666667e-9, rel=1e-12, abs=0)
    assert shifts.wc_triplets[(6, 1, "d")] == pytest.approx(-6.816933333333333e-9, rel=1e-12, abs=0)
    assert not uv_dim6.match_dim6_uv_all_to_chain({}, LambdaNP=1_000).to_theory_point().wc_triplets
    np.testing.assert_allclose(
        match_and_run_uv(uv).to_theory_point().wc_triplets[(6, 1, "d")],
        result.to_theory_point().wc_triplets[(6, 1, "d")], atol=0,
    )


def test_uv_dim6_vector_sign_and_universal_electroweak_shift():
    uv = {"V1": {"M": 5_000, "DV1DH": 0.2, "DV1l2": 1.0, "DV1d2": 0.4}}
    result = uv_dim6.match_dim6_uv_all_to_chain(uv, LambdaNP=5_000)
    assert result.smeft_hat["Old"] == pytest.approx(-0.4)
    assert result.smeft_hat["OHl(1)"] == pytest.approx(-0.2)
    assert result.smeft_hat["OHD"] == pytest.approx(-0.08)
    diagonal = result.to_theory_point().wc_triplets[(6, 1, "d")].diagonal()
    assert diagonal[0] != diagonal[1] and diagonal[1] == diagonal[2] != 0
    with pytest.raises(KeyError, match="unknown parameters"):
        uv_dim6.match_dim6_uv_all_to_chain({"S12": {"M": 5000, "DS12dl": 1}}, LambdaNP=5000)
    with pytest.raises(ValueError, match="below the SMEFT"):
        uv_dim6.match_dim6_uv_all_to_chain({"S12": {"M": 10, "DS12ld": 1}}, LambdaNP=5000)

    lam = 5000
    fixed = uv_dim6.match_dim6_uv_all_to_chain({"S4": {"M": lam, "DS4H3": 1}}, LambdaNP=lam)
    measured = uv_dim6.match_dim6_uv_all_to_chain(
        {"S4": {"M": lam, "DS4H3": 1}}, LambdaNP=lam, ew=uv_dim6.EWInputs(scheme="alpha_mz_gf")
    )
    assert fixed.smeft_hat["OH"] == 1
    assert fixed.wc_triplets and not measured.wc_triplets


def test_qcd_triangular_blocks_and_electroweak_boundaries():
    qcd = QCDInputs()
    time = CF * qcd.evolution_time(5000, 160)
    high = run_smeft_qcd({"OdLQLH1": 2.0}, mu_hi=5000, mu_lo=160, qcd=qcd)
    np.testing.assert_allclose(high["OdLQLH1"], 2.0 * np.exp(-6 * time))
    np.testing.assert_allclose(high["OdLQLH2"], high["OdLQLH1"] * 4 * time)
    assert qcd.evolution_time(160, 2) == pytest.approx(
        qcd.evolution_time(160, qcd.m_b) + qcd.evolution_time(qcd.m_b, 2)
    )
    left = evolve_left_qcd({"C3d(7)": 1.0, "C4u(7)": 1.0}, mu_hi=160, mu_lo=2, qcd=qcd)
    assert left["C3d(7)"] == pytest.approx(np.exp(8 * CF * qcd.evolution_time(160, 2)))
    assert left["C4u(7)"] == 1

    result = match_and_run_smeft([(5000, {"Ol2u2D2(2)": 2e-12})], qcd=qcd)
    tensor = match_and_run_uv({"T1": {"M": 5000, "gT1l2": 0.005, "gT1u2": 0.01}}, qcd=qcd)
    np.testing.assert_allclose(tensor.left_at_ew["C1u(8)"], result.left_at_ew["C1u(8)"], atol=0)
    p = np.exp(-8 / 3 * CF * qcd.evolution_time(160, 2))
    expected = result.left_at_ew["C1u(8)"][0, 0]
    assert result.left_at_hadronic["C5u(8)"][0, 0] == pytest.approx(
        -0.5 * (p - 1) * expected, rel=1e-12, abs=0
    )
    assert (8, 5, "u") in result.to_theory_point().wc_triplets
    with pytest.raises(NotImplementedError, match="OdLQLH2"):
        match_and_run_smeft([(5000, {"OdLQLH2": 1e-14})])

    scalar = match_and_run_smeft([(5000, {"OQuLLH": 1e-14})])
    scalar_point = scalar.to_theory_point()
    assert scalar_point.wc_triplets[(7, 4, "u")][0, 0] != 0
    np.testing.assert_array_equal(scalar_point.wc_triplets[(7, 4, "u")], scalar_point.wc_triplets[(7, 5, "u")])
    with pytest.raises(ValueError, match="vanishing diagonal"):
        validate_operator_coefficient((7, 3, "u"), np.eye(3) * 1e-7)

    dipole = np.zeros((3, 3))
    dipole[0, 1] = 1e-12
    result = match_and_run_smeft([(5000, {"OLHB": dipole})])
    coeff = result.to_theory_point().wc_triplets[(5, 1, "")]
    np.testing.assert_array_equal(coeff, -coeff.T)
    assert coeff[0, 1].real > 0.0
    down = match_and_run_smeft([(5000, {"OdQLLHScalar": 1e-14, "OdQLLHTensor": dipole})])
    down_coefficients = down.to_theory_point().wc_triplets
    np.testing.assert_array_equal(down_coefficients[(7, 4, "d")], -down_coefficients[(7, 5, "d")])
    down_tensor = down_coefficients[(7, 3, "d")]
    np.testing.assert_array_equal(down_tensor, -down_tensor.T)
    assert down_tensor[0, 1].real < 0
    mixed = match_and_run_smeft([(5000, {"Old": 2e-8}), (3000, {"Old": 2e-8 * np.eye(3)})])
    np.testing.assert_allclose(mixed.to_theory_point().wc_triplets[(6, 1, "d")],
                               np.diag([2e-8, 1e-8, 1e-8]), atol=0)


def test_total_derivative_matches_momentum_weighted_vector_current():
    coeff = np.diag([1e-8, 0, 0])
    q2 = -0.04**2
    kinematics = {"E_nu": 0.03, "q2": q2, "qabs": 0.04}
    derivative = left_to_ci({(8, 5, "u"): coeff}, **kinematics)
    vector = left_to_ci({(6, 1, "u"): -q2 * coeff}, **kinematics)
    for derivative_values, vector_values in ((derivative.p, vector.p), (derivative.n, vector.n)):
        for index in derivative_values:
            np.testing.assert_array_equal(derivative_values[index], vector_values[index])


def test_uv_likelihood_scans_apply_correlated_coefficients():
    experiment = load_experiment("CsI2021")
    numerics = {"CsI2021": {"n_er": 4, "n_enu": 8, "n_pe_bin": 4}}

    def point_at(yd, yu=0):
        models = {"S12": {"M": 5000, "DS12ld": yd}, "S13": {"M": 5000, "DS13lu": yu}}
        return match_and_run_uv(models).to_theory_point()

    one = scan_uv([experiment], point_at, [0, 6, 12], numerics=numerics)
    two = scan_uv([experiment], point_at, [0, 6, 12], [0, 6], numerics=numerics)
    assert one.threshold == 2.71 and two.threshold == 4.61
    np.testing.assert_allclose(one.scan.chi2, two.scan.chi2_grid[0], rtol=1e-13)
    direct = predict_experiment(experiment, parameters=point_at(6, 6), backend="slow", numerics=numerics["CsI2021"])
    assert two.scan.chi2_grid[1, 1] == pytest.approx(evaluate_experiment(experiment, direct).chi2, rel=1e-10)


def test_parser_and_explicit_lnv_transition():
    assert parse_coefficients("C(6,1)_u = 1e-6+2e-7i # GeV^-2") == {(6, 1, "u"): 1e-6 + 2e-7j}
    with pytest.raises(ValueError, match="duplicate"):
        parse_coefficients("C(6,1)_u = 1\nC(6,1)_u = 2")
    with pytest.raises(ValueError, match="explicit LNV transition"):
        wilson_matrices({(5, 1, ""): 1}, "all")
    matrix = wilson_matrices({(5, 1, ""): 2j}, "e->mu")[(5, 1, "")]
    assert matrix[1, 0] == 2j
    assert np.count_nonzero(matrix) == 1


def test_fast_roundtrip_retains_source_selection_and_likelihood(tmp_path):
    exp = load_experiment("CsI2021")
    numerics = {"n_er": 4, "n_enu": 8, "n_pe_bin": 4}
    path = save_kernel(build_kernel(exp, numerics), tmp_path)
    run = read_kernel(exp, path)
    baseline = predict(run, {})
    slow = predict_experiment(exp, backend="slow", numerics=numerics)
    np.testing.assert_allclose(baseline.counts, slow.counts, rtol=1e-10, atol=1e-12)
    for mode in ("mu", "mub"):
        updated = predict(run, {(6, 1, "u"): 1e-6}, mode, baseline=baseline)
        old = baseline.combined_prediction.components
        new = updated.combined_prediction.components
        selected = [key for key in new if key[0] == LEGACY_COMPONENT_IDS[mode]]
        assert any(np.any(new[key] != old[key]) for key in selected)
        for key in new.keys() - set(selected):
            np.testing.assert_array_equal(new[key], old[key])
    profile = _likelihood(run, "IRLS", "piecewise_asym")
    assert profile(baseline.counts).chi2 == pytest.approx(evaluate_experiment(exp, baseline).chi2)
    key = (6, 1, "u")
    objective, _, _ = make_objective({"CsI2021": run}, lambda x: {key: 1e-6 * x}, 1, "e")
    direct = predict(run, {key: 1e-6 * 0.31}, "e")
    assert objective(0.31) == pytest.approx(evaluate_experiment(exp, direct).chi2, rel=1e-10)


def test_cutoff_band_preserves_zero_and_open_scan_edges():
    bounds = {"left": -1e-6, "right": 4e-6, "closed_left": True, "closed_right": True}
    band = cutoff_band(bounds, dimension=6)
    assert band["lambda_min_GeV"] == pytest.approx(500)
    assert band["lambda_max_GeV"] is None
    assert band["unbounded_above"]
    assert cutoff_band({**bounds, "closed_right": False}, dimension=6)["lambda_min_GeV"] is None


def test_refined_cutoff_minimum_brackets_a_narrow_island(monkeypatch):
    def objective(x):
        return 10_000 * (x - 0.3) ** 2

    monkeypatch.setattr(statistics, "make_objective", lambda *args, **kwargs: (objective, lambda x: {}, False))
    result, _ = statistics.scan_cutoff(
        {}, (6, 1, "u"), np.array([-1.0, 0.0, 1.0]), "e",
        coupling=1, ar_method="IRLS", ar_errors="piecewise_asym",
    )
    band, = result["levels"][0]["bands"]
    width = np.sqrt(2.71) / 100
    assert (band["left"], band["right"]) == pytest.approx((0.3 - width, 0.3 + width))
    assert not band["contains_sm"]
