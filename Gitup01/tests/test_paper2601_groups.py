"""Regression tests for the editable multi-experiment composition layer."""
import json
from pathlib import Path
import sys

import numpy as np
import pytest

HERE = Path(__file__).resolve().parents[1] / "workflows/reproductions/paper2601_chi2"
sys.path.insert(0, str(HERE))
from group_statistics import GroupedPlane, fit_plane, read_groups


class QuadraticPlane:
    kind = "NSI"
    parameters = ("uV", "dV")
    reference = (0., 0.)
    flat = False

    def __init__(self, center, offset):
        self.center = np.array(center)
        self.offset = offset

    def cost(self, points):
        return self.offset + np.sum((np.asarray(points) - self.center)**2, axis=-1)

    def make_domain(self, level):
        return {
            "center": self.center,
            "transform": np.eye(2) * np.sqrt(level - self.offset) * 1.01,
            "bounds": ((-1., 1.), (-1., 1.)),
        }


def test_group_delta_uses_new_minimum():
    first, second = QuadraticPlane([-.3, .2], 1.), QuadraticPlane([.5, -.4], 3.)
    group = GroupedPlane("joint", [first, second])
    fit = fit_plane(group, 101)
    np.testing.assert_allclose(fit["best_fit"], [.1, -.1], atol=1e-7)
    assert fit["chi2_min"] == pytest.approx(4.5)
    assert fit["chi2_SM"] == pytest.approx(4.54)
    assert fit["threshold"] == 4.61


def test_same_observation_can_appear_across_groups_but_not_twice_within_group(tmp_path):
    config = tmp_path / "groups.json"
    row = {"id": "a", "label": "One sample", "color": "blue", "members": ["x"]}
    joint = {**row, "id": "joint", "members": ["x", "y"]}
    config.write_text(json.dumps({"groups": [row, joint]}), encoding="utf-8")
    assert [g.members for g in read_groups(config, ("x", "y"))] == [("x",), ("x", "y")]
    joint["members"] = ["x", "x"]
    config.write_text(json.dumps({"groups": [row, joint]}), encoding="utf-8")
    with pytest.raises(ValueError, match="distinct observations"):
        read_groups(config, ("x", "y"))
