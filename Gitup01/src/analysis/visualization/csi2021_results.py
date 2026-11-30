"""Export the CsI2021 cross section, time projections and weak-angle profile."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import matplotlib

if __name__ == "__main__":
    matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np

from common.foundation import constants
from physics.nuclear.response import ResponseDB
from physics.rates.differential import differential_flavor_kernel_nn
from physics.theory.kinematics import two_body_recoil_max_GeV

from . import sm_results
from .themes import plot_template, theme_styles


ISOTOPES = (("Cs133", r"$^{133}\mathrm{Cs}$", "amber"),
            ("I", r"$^{127}\mathrm{I}$", "magenta"))
PROFILE_ID = "CsI2021__sin2thetaW"


def plot_cross_section(nuclear_file, energy_MeV, weak_angle, theme):
    db = ResponseDB(nuclear_file)
    fig, (ax,) = sm_results.result_canvas(theme, "double_single")
    arrays = {}
    endpoints = {}
    for key, label, color in ISOTOPES:
        response = db.get(key)
        mass = response.get_basic("A") * constants.AMU_GEV
        endpoint = two_body_recoil_max_GeV(energy_MeV * constants.MeV, mass) / constants.keV
        recoil = np.linspace(0, np.nextafter(endpoint, 0), 241)
        sigma = np.array([
            differential_flavor_kernel_nn(
                response, t, energy_MeV, include_sm=True, sin2thetaW=weak_angle,
                basis="np",
            ).kernel_cm2_per_keV[1, 1].real
            for t in recoil
        ])
        arrays[f"{key}_recoil_keV"] = recoil
        arrays[f"{key}_dsigma_cm2_per_keV"] = sigma
        endpoints[key] = endpoint
        ax.plot(recoil, sigma / 1e-40, markevery=(20, 40), **theme.line_style(color, label=label))
    ax.set(xlabel=r"Nuclear recoil energy $T$ [keV$_{\rm nr}$]",
           ylabel=r"$\mathrm{d}\sigma/\mathrm{d}T$ [$10^{-40}$ cm$^2$/keV$_{\rm nr}$]",
           xlim=(0, 1.04 * max(endpoints.values())), ylim=(0, None))
    ax.set_title(rf"CsI2021 SM cross section ($E_\nu={energy_MeV:.3f}$ MeV)")
    plot_template.style_axis(ax, theme)
    sm_results.legend(fig, [ax], [label for _, label, _ in ISOTOPES], 2)
    return fig, arrays, endpoints


def draw_weak_angle(ax, angle, delta, result, theme):
    x_min, x_max = .15, .32
    visible = (angle >= x_min) & (angle <= x_max)
    profile_label, best_label, sm_label = "Profiled curve", "Best fit", "Benchmark SM"
    plot_angle, plot_delta = angle[visible], delta[visible]
    marker_indices = np.arange(35, plot_angle.size, 120)
    marker_indices = marker_indices[np.abs(plot_angle[marker_indices] - result["best_fit"]) > .012]
    ax.plot(plot_angle, plot_delta, markevery=marker_indices.tolist(),
            **theme.line_style("blue", label=profile_label))
    best = theme.line_style("blue", label=best_label)
    best.update(linestyle="None", markerfacecolor=theme.cfg["markers"]["open_marker_face"])
    ax.plot(result["best_fit"], 0, zorder=5, **best)
    ax.axvline(result["reference_point"], label=sm_label, **theme.reference_style())
    threshold_style = theme.reference_style()
    threshold_style["linewidth"] = theme.cfg["lines"]["threshold_pt"]
    for key, level in result["thresholds_1d"].items():
        ax.axhline(level, zorder=1, **threshold_style)
        ax.annotate(key.replace("percent", "%"), (1, level), xycoords=ax.get_yaxis_transform(),
                    xytext=(-4, 2), textcoords="offset points", ha="right", va="bottom",
                    fontsize=theme.cfg["typography"]["annotation_pt"])
    ax.set(xlabel=r"Weak mixing angle $\sin^2\theta_W$", ylabel=r"$\Delta\chi^2$",
           xlim=(x_min, x_max), ylim=(-.26, 1.12 * delta[visible].max()))
    plot_template.style_axis(ax, theme)


def plot_weak_angle(curve_file, result_file, theme):
    result = json.loads(result_file.read_text(encoding="utf-8"))["scans"][PROFILE_ID]
    with np.load(curve_file, allow_pickle=False) as scan:
        angle, chi2, delta = scan["grid"], scan["chi2"], scan["delta_chi2"]
    np.testing.assert_allclose(delta, chi2 - result["chi2_min"], rtol=1e-12, atol=1e-12)
    fig, (ax,) = sm_results.result_canvas(theme, "double_single")
    draw_weak_angle(ax, angle, delta, result, theme)
    ax.set_title("CsI2021 weak mixing angle (nine-bin energy likelihood)")
    sm_results.legend(fig, [ax], ["Profiled curve", "Best fit", "Benchmark SM"], 3)
    return fig, {"sin2thetaW": angle, "chi2": chi2, "delta_chi2": delta}, result


def main():
    project = Path(__file__).resolve().parents[3]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--counts-input-dir", required=True, type=Path)
    parser.add_argument("--profile-run", required=True, type=Path)
    parser.add_argument("--output-dir", type=Path, default=Path(__file__).with_name("csi2021_figures"))
    args = parser.parse_args()

    contract_file = project / (
        "workflows/cevns-pyeft/runs/COHERENT_CsI/CsI2021/time_resolved/P03_PHYSICS_CONTRACT.yaml"
    )
    contract = json.loads(contract_file.read_text(encoding="utf-8"))
    claims = {key: value["value"] for section in contract["sections"].values()
              for key, value in section["fields"].items()}
    energy_MeV = claims["C_LINE"]
    weak_angle = claims["C_SIN2_PAPER"]
    nuclear_file = project / "data/responses/responses_all.json"
    profile_file = args.profile_run / "scans" / f"{PROFILE_ID}.npz"
    result_file = args.profile_run / "RESULTS.json"
    counts_file = args.counts_input_dir / "csi2021_time_components.npz"
    frozen_manifest = args.counts_input_dir / "SOURCE_MANIFEST.json"
    source = json.loads(frozen_manifest.read_text(encoding="utf-8"))[counts_file.name]
    if sm_results.sha256(counts_file) != source["sha256"]:
        raise ValueError(f"Frozen input changed: {counts_file}")

    theme = plot_template.load_theme()
    cross_fig, cross_data, endpoints = plot_cross_section(nuclear_file, energy_MeV, weak_angle, theme)
    events_fig, totals = sm_results.csi_time(args.counts_input_dir, theme)
    profile_fig, profile_data, profile = plot_weak_angle(profile_file, result_file, theme)
    figures = {
        "CsI2021_Cross_Section": cross_fig,
        "CsI2021_Theoretical_Events": events_fig,
        "CsI2021_Weak_Angle": profile_fig,
    }
    output = args.output_dir
    output.mkdir(parents=True, exist_ok=False)
    files = []
    for stem, fig in figures.items():
        files.extend(plot_template.export(fig, output / stem, theme))
        plt.close(fig)
    array_file = output / "plot_data.npz"
    np.savez_compressed(array_file, **cross_data, **profile_data)
    files.append(array_file)
    theme_file = Path(theme_styles.__file__).with_name("PAPER_THEME.json")
    database = (nuclear_file, contract_file, counts_file, profile_file, result_file)
    code = (__file__, sm_results.__file__, plot_template.__file__, theme_styles.__file__)
    manifest = {
        "theme_version": theme.cfg["version"],
        "theme_sha256": sm_results.sha256(theme_file),
        "inputs_sha256": {p.resolve().as_posix(): sm_results.sha256(p) for p in database},
        "code_sha256": {Path(p).name: sm_results.sha256(Path(p)) for p in code},
        "cross_section": {"energy_MeV": energy_MeV, "sin2thetaW": weak_angle,
                          "recoil_endpoints_keV": endpoints},
        "time_events": {**totals, "original_source": source["source"]},
        "weak_angle_profile": {key: profile[key] for key in (
            "best_fit", "chi2_min", "reference_point", "intervals", "thresholds_1d", "method"
        )},
        "artifacts_sha256": {path.name: sm_results.sha256(path) for path in files},
    }
    (output / "MANIFEST.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(f"Exported {len(figures)} CsI2021 figures to {output}")


if __name__ == "__main__":
    main()
