"""Independent-observation composition for signed cutoff and ee NSI fits."""
from dataclasses import dataclass
import json
from pathlib import Path
import re
import sys

import contourpy
import numpy as np
from scipy.ndimage import label

ROOT = Path(__file__).resolve().parents[3]
REPRODUCTIONS = Path(__file__).resolve().parents[1]
sys.path[:0] = [
    str(REPRODUCTIONS / "cutoff_scales"),
    str(REPRODUCTIONS / "two_d_benchmark"),
    str(ROOT / "src"),
    str(ROOT),
]
from inference import scan
from models import LEVELS, TerrestrialPlane
from plane_inference import grid_points, minimize_plane, refine_paths
from run_joint import CombinedObjective, block_least_squares, channel_data

WINDOW = ((-1., 1.), (-1., 1.))


@dataclass(frozen=True)
class Group:
    id: str
    label: str
    color: str
    members: tuple[str, ...]


def read_groups(path, available):
    """Validate sample identities before any forward model is loaded."""
    raw = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    groups = []
    seen = set()
    for row in raw["groups"]:
        group = Group(row["id"], row["label"], row["color"], tuple(row["members"]))
        if not re.fullmatch(r"[A-Za-z0-9_-]+", group.id) or group.id in seen:
            raise ValueError(f"Invalid or duplicate group ID: {group.id}")
        if not group.label.strip() or not group.members or len(set(group.members)) != len(group.members):
            raise ValueError(f"{group.id}: group must have a label and distinct observations")
        unknown = set(group.members) - set(available)
        if unknown:
            raise ValueError(f"{group.id}: unknown observations {sorted(unknown)}")
        groups.append(group)
        seen.add(group.id)
    if not groups:
        raise ValueError("Select at least one comparison group")
    return groups


class GroupedPlane:
    """Compose compatible absolute chi-square surfaces over common coordinates."""

    def __init__(self, name, planes):
        self.planes = tuple(planes)
        base = self.planes[0]
        self.analysis, self.key = name, f"{name}__NSI_ee"
        self.kind, self.parameters, self.reference = base.kind, base.parameters, base.reference
        if any((p.kind, p.parameters, p.reference) != (self.kind, self.parameters, self.reference)
               for p in self.planes):
            raise ValueError(f"{name}: incompatible plane coordinates")
        self.flat = all(p.flat for p in self.planes)
        self.best_fit_semantics = "minimum of the sum of independent profiled chi-square functions"
        total_level = float(self.cost(self.reference)) + max(LEVELS.values()) + .25
        domains = [(type(p).__name__, p.make_domain(total_level)) for p in self.planes if not p.flat]
        if not domains:
            self.domain = {"kind": "flat_real_plane", "bounds": WINDOW}
            return
        # Every nonnegative component must be below the absolute joint level.
        # The smallest enclosing member ellipse gives a conditioned search box.
        key, domain = min(domains, key=lambda item: abs(np.linalg.det(item[1]["transform"])))
        self.domain = {
            **domain, "bound_source": key, "component_bounds": dict(domains),
            "proof": "Each nonnegative component must be below joint chi2(SM) + maximum threshold + margin.",
        }

    def cost(self, points):
        return sum(plane.cost(points) for plane in self.planes)

    map = TerrestrialPlane.map
    inverse = TerrestrialPlane.inverse


def fit_cutoff(objectives, dimension, *, grid_size=1025):
    """Use existing profile, signed-root search and cutoff conversion code."""
    objectives = tuple(objectives)
    objective = (objectives[0] if len(objectives) == 1
                 else CombinedObjective(objectives, objectives[0].coefficient_scale))
    domain, proof = objective.domain()
    fit = scan(
        objective, domain, coefficient_scale=objective.coefficient_scale, dimension=dimension,
        rational=objective.rational, no_sensitivity=objective.no_sensitivity, grid_size=grid_size,
    )
    audit_points = [0.] + [root["x"] for root in fit["root_checks"]]
    if fit["bestfit_x"] is not None:
        audit_points.append(fit["bestfit_x"])
    errors = [abs(block_least_squares(channel_data(objective, x))[0] - objective(x))
              for x in audit_points]
    np.testing.assert_allclose(errors, 0, atol=3e-8)
    fit.update({"domain_proof": proof, "least_squares_checks": len(errors),
                "max_least_squares_abs_error": max(errors)})
    return fit, objective


def fit_plane(plane, grid_size):
    """Fit in the enclosed domain, then sample both domain and display window."""
    fit = minimize_plane(plane, {"scans": {}})
    minimum = fit["chi2_min"]
    level = LEVELS["90percent"]
    views = {}
    for name, bounds in (("conditioned", plane.domain["bounds"]), ("paper_window", WINDOW)):
        x, y, xy = grid_points(bounds, grid_size)
        conditioned = name == "conditioned"
        cost = (lambda points: plane.cost(plane.map(points))) if conditioned else plane.cost
        chi2 = np.asarray(cost(xy.reshape(-1, 2))).reshape(grid_size, grid_size)
        delta = chi2 - minimum
        if not np.isfinite(delta).all() or delta.min() < -2e-6:
            raise ValueError(f"{plane.key}: invalid chi-square grid or a better minimum")
        allowed = delta <= level
        touches_edge = bool(allowed[0].any() or allowed[-1].any() or allowed[:, 0].any() or allowed[:, -1].any())
        if conditioned and touches_edge and not plane.flat:
            raise ValueError(f"{plane.key}: allowed region reaches the enclosing boundary")
        generator = contourpy.contour_generator(x=x, y=y, z=delta)
        paths = refine_paths(generator.lines(level), cost, bounds, minimum, level, x[1] - x[0])
        max_residual = max((path["max_level_residual"] for path in paths), default=0.)
        if max_residual > .025:
            raise ValueError(f"{plane.key}: contour refinement residual {max_residual:.3g}; refine the grid")
        for path in paths:
            if conditioned:
                path["coordinates"] = plane.map(path["coordinates"])
        views[name] = {
            "arrays": {"x": x, "y": y, "chi2": chi2, "delta_chi2": delta, "allowed_90": allowed},
            "paths": paths, "touches_edge": touches_edge, "allowed_fraction": float(allowed.mean()),
            "components_on_grid": int(label(allowed, np.ones((3, 3)))[1]),
            "max_contour_residual": max_residual,
        }
    return {**fit, "threshold": level, "domain": plane.domain,
            "chi2_SM": float(plane.cost(plane.reference)), "views": views}
