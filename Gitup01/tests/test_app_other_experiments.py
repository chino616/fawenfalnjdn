"""Verify the APP's dedicated response, reconstruction and statistics routes."""
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from extensions.streamlit_app.adapters.other_experiments import conus_point, prepare_solar, solar_point


ROOT = Path(__file__).resolve().parents[1]
CONTEXT = SimpleNamespace(data_dir=ROOT / "data", responses_path=ROOT / "data/responses/responses_all.json")
NUMERICS = {"n_er": 9, "n_enu": 12}


def prepare(detector, analysis, *, sample=None, tail="bounded"):
    return prepare_solar(CONTEXT, detector, analysis, sample=sample, tail=tail,
                         propagation="nsi_msw", composition="gs98", vector={})


@pytest.mark.parametrize("detector,bins", [("PandaX-4T", 8), ("XENONnT", 3)])
def test_multibin_detector_axes_and_component_totals(detector, bins):
    result = solar_point(prepare(detector, "Multibin SM (nuclear response)"), NUMERICS)
    assert len(result["rows"]) == bins
    assert "profile_chi2" not in result["metadata"]
    assert sum(row["events"] for row in result["rows"]) == pytest.approx(
        sum(row["events"] for row in result["components"])
    )


def test_xenon_unmeasured_tail_and_energy_resolved_fast():
    sample = "XENONnT"
    sm = solar_point(prepare(sample, "Single-bin SM", sample=sample), NUMERICS)
    metadata = sm["metadata"]
    assert metadata["coverage_complete"] is False
    assert "profile_chi2" not in metadata
    low, high = metadata["full_signal_bounds"]
    assert low == pytest.approx(sm["rows"][0]["events"]) and high > low > 0
    exp = prepare(sample, "Single-bin electron NSI", sample=sample, tail="flat_sensitivity")
    nsi = solar_point(exp, NUMERICS, backend="fast", epsilons=(.05, -.03))
    assert nsi["metadata"]["kernel"] == "energy_resolved_ee_vector_nsi_v1"
    assert nsi["metadata"]["coverage_complete"] is True
    assert nsi["metadata"]["experimental_efficiency_coverage_complete"] is False
    assert nsi["metadata"]["profile_chi2"] >= 0


def test_conus_benchmark_uses_identical_bins_and_fit_on_slow_and_fast():
    slow = conus_point("slow", 9, 12, {"epsilon_ee_uV": .10})
    fast = conus_point("fast", 9, 12, {"epsilon_ee_uV": .10})
    assert len(fast["rows"]) == 19
    assert (fast["rows"][0]["left"], fast["rows"][-1]["right"]) == (160, 350)
    assert any(row["observed_signed_excess_per_kg_per_bin"] < 0 for row in fast["rows"])
    np.testing.assert_allclose([row["events"] for row in slow["rows"]], [row["events"] for row in fast["rows"]],
                               atol=1e-11, rtol=1e-9)
    assert fast["metadata"]["profile_chi2"] == pytest.approx(slow["metadata"]["profile_chi2"], rel=1e-10)

