"""Plot the CsI2021 two-dimensional NSI benchmark and the M-channel response."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import matplotlib

if __name__ == "__main__":
    matplotlib.use("Agg")

import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
import numpy as np

from common.foundation import constants
from physics.nuclear.response import ResponseDB
from physics.rates.differential import _sm_left_dim6
from physics.theory.kinematics import two_body_recoil_max_GeV
from physics.theory.li2026.amplitude import _build_ci_basis, flavor_kernel_onebody_li2026
from physics.theory.li2026.flavor import FLAVOR_ORDER
from physics.theory.li2026.lec import DEFAULT_LECS
from physics.theory.li2026.left_to_ci import left_to_ci
from physics.theory.li2026.responses import compute_R_matrices

from . import sm_results
from .themes import plot_template, theme_styles


NSI_CASE = "CsI2021__NSI_ee"
CONFIDENCE_STYLES = (("68percent", "-"), ("90percent", "--"), ("95percent", ":"))
NUCLEON_PAIR_STYLES = ((0, 0, "$pp$", "-"), (0, 1, "$pn$", "--"), (1, 1, "$nn$", ":"))


def plot_nsi_plane(benchmark, theme):
    result_file = benchmark / "RESULTS.json"
    report = json.loads(result_file.read_text(encoding="utf-8"))
    model = report["scans"][NSI_CASE]
    thresholds = report["thresholds_2d"]
    minimum = model["fit"]["chi2_min"]
    info = model["views"]["paper_window"]
    surface_file, contour_file = (benchmark / info[key] for key in ("surface", "contours"))
    for key, file in (("surface", surface_file), ("contours", contour_file)):
        if sm_results.sha256(file) != info[f"{key}_sha256"]:
            raise ValueError(f"Saved benchmark hash mismatch: {file}")
    with np.load(surface_file, allow_pickle=False) as source:
        x, y = source["axis_a"], source["axis_b"]
        chi2, delta = source["chi2"], source["delta_chi2"]
    np.testing.assert_allclose(chi2 - minimum, delta, atol=1e-12, rtol=1e-12)
    vertices = sm_results.read_csv(contour_file)
    arrays = {"paper_window_x": x, "paper_window_y": y, "paper_window_delta_chi2": delta,
              "paper_window_contours": vertices}
    metadata = {
        "case": NSI_CASE, "parameters": model["parameters"], "chi2_min": minimum,
        "sm_point": model["reference_point"], "sm_delta_chi2": model["reference_chi2"] - minimum,
        "thresholds_2d": thresholds, "degenerate_minima": model["fit"]["degenerate_minima"],
    }

    fig, (ax,) = plot_template.new_figure("single_column", theme)
    fig.subplots_adjust(left=.20, right=.965, bottom=.20, top=.86)
    handles, path_count = draw_nsi_plane(ax, arrays, metadata, theme)
    ax.set_title("CsI2021 NSI constraints")
    ax.legend(handles=handles, loc="lower left")
    metadata["views"] = {"paper_window": {"grid_shape": list(chi2.shape), "contour_paths": path_count}}
    return fig, arrays, metadata, [result_file, surface_file, contour_file]


def draw_nsi_plane(ax, arrays, metadata, theme):
    x, y, delta, vertices = (arrays[f"paper_window_{key}"] for key in ("x", "y", "delta_chi2", "contours"))
    thresholds = metadata["thresholds_2d"]
    color = theme.line_style("blue")["color"]
    line_width = theme.cfg["lines"]["contour_pt"]
    sm_style = {
        "marker": theme.cfg["default_roles"]["data_or_total"]["marker"],
        "linestyle": "none", "markersize": theme.cfg["markers"]["theory_pt"],
        "color": theme.cfg["colors"]["ink"],
        "markerfacecolor": theme.cfg["markers"]["open_marker_face"],
    }
    path_count = {}
    ax.contourf(x, y, delta, levels=[min(0, float(delta.min())), thresholds["95percent"]],
                colors=[color], alpha=theme.cfg["fills"]["contour_alpha"], zorder=1)
    for level, pattern in CONFIDENCE_STYLES:
        rows = vertices[vertices["confidence"] == level]
        np.testing.assert_allclose(rows["actual_delta_chi2"], thresholds[level], rtol=0, atol=1e-7)
        components = np.unique(rows["component"])
        path_count[level] = len(components)
        for component in components:
            branch = np.sort(rows[rows["component"] == component], order="vertex")
            ax.plot(branch["x"], branch["y"], color=color, linestyle=pattern,
                    linewidth=line_width, zorder=3)
    ax.plot(*metadata["sm_point"], zorder=5, **sm_style)
    ax.set(xlabel=r"$\epsilon_{ee}^{uV}$", ylabel=r"$\epsilon_{ee}^{dV}$",
           xlim=(x[0], x[-1]), ylim=(y[0], y[-1]))
    ax.set_xticks(np.linspace(x[0], x[-1], 5))
    ax.set_yticks(np.linspace(y[0], y[-1], 5))
    plot_template.style_axis(ax, theme)
    handles = [
        Line2D([], [], color=color, linestyle=pattern, linewidth=line_width,
               label=f"{level[:2]}% ({thresholds[level]:.2f})")
        for level, pattern in CONFIDENCE_STYLES
    ]
    handles.append(Line2D([], [], label="SM point", **sm_style))
    return handles, path_count


def calculate_mm(nuclear_file, energy_MeV, weak_angle):
    response = ResponseDB(nuclear_file).get("Cs133")
    energy = energy_MeV * constants.MeV
    mass = response.get_basic("A") * constants.AMU_GEV
    b = response.get_basic("b")
    endpoint = two_body_recoil_max_GeV(energy, mass) / constants.keV
    recoil = np.linspace(0, np.nextafter(endpoint, 0), 241)
    mu = FLAVOR_ORDER.index("mu")
    left = _sm_left_dim6(True, weak_angle)
    particle, nuclear, kernel_reference = [], [], []
    for t_kev in recoil:
        t = t_kev * constants.keV
        qabs2 = 2 * mass * t
        qabs = np.sqrt(qabs2)
        ci = left_to_ci(left, E_nu=energy, q0=t, q2=t*t-qabs2,
                        qabs=qabs, qabs2=qabs2, mA=mass)
        matrix = compute_R_matrices(
            _build_ci_basis(basis="np", ci_obj=ci), E_nu=energy, qabs=qabs,
            qabs2=qabs2, mA=mass, mN=DEFAULT_LECS.m_N, basis="np",
        )["MM"]
        particle.append(matrix[mu, mu])
        nuclear.append(response.W_np("M", constants.y_from_qb(qabs, b)))
        reference = flavor_kernel_onebody_li2026(
            response, E_nu_GeV=energy, ER_keV=t_kev, left_hat=left, basis="np"
        )
        kernel_reference.append(reference.pieces["M"][mu, mu])

    particle, nuclear = np.asarray(particle), np.asarray(nuclear)
    kernel = np.einsum("tij,tij->t", particle, nuclear)
    np.testing.assert_allclose(kernel, kernel_reference, rtol=1e-12, atol=1e-22)
    np.testing.assert_allclose(particle.imag, 0, atol=1e-25)
    np.testing.assert_allclose(particle[:, 0, 1], particle[:, 1, 0], rtol=1e-13, atol=1e-25)
    np.testing.assert_allclose(nuclear[:, 0, 1], nuclear[:, 1, 0], rtol=1e-13, atol=1e-12)
    return {"recoil_keV": recoil, "r_mm_GeV_minus2": particle.real, "w_mm": nuclear,
            "k_m_GeV_minus2": kernel.real, "k_m_runtime_GeV_minus2": np.real(kernel_reference)}, endpoint


def plot_mm(data, endpoint, energy_MeV, theme):
    fig, axes = sm_results.result_canvas(theme, "double_1x3")
    fig.subplots_adjust(top=.74, wspace=.38)
    recoil = data["recoil_keV"]
    color = theme.line_style("blue")["color"]
    line_width = theme.cfg["lines"]["primary_pt"]
    xlim = (0, endpoint * 1.025)
    for ax in axes:
        ax.set(xlim=xlim, xlabel=r"$T_{\rm nr}$ [keV]")
        plot_template.style_axis(ax, theme)
    for ax, matrix in zip(axes[:2], (data["r_mm_GeV_minus2"], data["w_mm"])):
        for i, j, label, pattern in NUCLEON_PAIR_STYLES:
            ax.plot(recoil, matrix[:, i, j], label=label, color=color,
                    linestyle=pattern, linewidth=line_width)
        ax.ticklabel_format(axis="y", style="sci", scilimits=(-2, 2), useMathText=True)
    axes[2].plot(recoil, data["k_m_GeV_minus2"], color=color, linewidth=line_width)
    axes[2].ticklabel_format(axis="y", style="sci", scilimits=(-2, 2), useMathText=True)
    axes[0].set_title(r"(a) Particle response $R_{MM,\mu\mu}$", pad=16)
    axes[1].set_title(r"(b) Nuclear response $W_{MM}$", pad=16)
    axes[2].set_title(r"(c) Contracted kernel $K_{\mu\mu}^{(M)}$", pad=16)
    axes[0].set_ylabel(r"$R_{MM,\mu\mu}^{NN'}$ [GeV$^{-2}$]")
    axes[1].set_ylabel(r"$W_{MM}^{NN'}$ [dimensionless]")
    axes[2].set_ylabel(r"$K_{\mu\mu}^{(M)}$ [GeV$^{-2}$]")
    fig.legend(*axes[1].get_legend_handles_labels(), loc="upper center",
               bbox_to_anchor=(.53, .99), ncol=3,
               title=rf"$^{{133}}\mathrm{{Cs}}$ SM, $E_\nu={energy_MeV:.3f}$ MeV")
    return fig


def main():
    project = Path(__file__).resolve().parents[3]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--two-d-run", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, default=Path(__file__).with_name("csi2021_figures"))
    args = parser.parse_args()
    contract_file = project / (
        "workflows/cevns-pyeft/runs/COHERENT_CsI/CsI2021/time_resolved/P03_PHYSICS_CONTRACT.yaml"
    )
    cfg = json.loads(contract_file.read_text(encoding="utf-8"))
    claims = {key: value["value"] for section in cfg["sections"].values()
              for key, value in section["fields"].items()}
    energy, weak_angle = claims["C_LINE"], claims["C_SIN2_PAPER"]
    nuclear_file = project / "data/responses/responses_all.json"
    theme = plot_template.load_theme()
    plane, plane_data, plane_info, inputs = plot_nsi_plane(args.two_d_run, theme)
    mm_data, endpoint = calculate_mm(nuclear_file, energy, weak_angle)
    mm = plot_mm(mm_data, endpoint, energy, theme)
    figures = {"CsI2021_Chi2_2D": plane, "CsI2021_R_W_K_MM": mm}
    output = args.output_dir
    array_file = output / "supplement_data.npz"
    manifest_file = output / "SUPPLEMENT_MANIFEST.json"
    expected = [output / f"{stem}.{ext}" for stem in figures for ext in theme.cfg["export"]["formats"]]
    if any(path.exists() for path in (*expected, array_file, manifest_file)):
        raise FileExistsError("Choose a new supplement output directory")
    files = []
    for stem, figure in figures.items():
        files.extend(plot_template.export(figure, output / stem, theme))
        plt.close(figure)
    np.savez_compressed(array_file, **plane_data, **mm_data)
    files.append(array_file)
    code = (__file__, sm_results.__file__, plot_template.__file__, theme_styles.__file__)
    manifest = {
        "theme_version": theme.cfg["version"],
        "theme_sha256": sm_results.sha256(Path(theme_styles.__file__).with_name("PAPER_THEME.json")),
        "inputs_sha256": {p.resolve().as_posix(): sm_results.sha256(p) for p in
                          [*inputs, contract_file, nuclear_file]},
        "code_sha256": {Path(p).name: sm_results.sha256(Path(p)) for p in code},
        "nsi_plane": plane_info,
        "mm_response": {
            "target": "Cs133", "incident_flavor": "mu", "interaction": "SM",
            "basis": ["p", "n"], "energy_MeV": energy, "sin2thetaW": weak_angle,
            "recoil_endpoint_keV": endpoint, "recoil_nodes": len(mm_data["recoil_keV"]),
            "max_abs_kernel_closure_GeV_minus2": float(np.max(np.abs(
                mm_data["k_m_GeV_minus2"] - mm_data["k_m_runtime_GeV_minus2"]
            ))),
        },
        "artifacts_sha256": {p.name: sm_results.sha256(p) for p in files},
    }
    manifest_file.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Exported two CsI2021 figures to {output}")


if __name__ == "__main__":
    main()
