"""Plot frozen SM results for CONUS+, COHERENT and solar xenon analyses."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import matplotlib

if __name__ == "__main__":
    matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
from scipy.stats import chi2

from .themes.plot_template import export, load_theme, new_figure, style_axis


INPUT_FILES = (
    "conus_plus.csv", "csi2017.csv", "ar2020.csv", "csi2021_time_components.npz",
    "solar_singlebin.csv", "pandax_multibin.csv", "xenonnt_multibin.csv",
)
CSI_TIME_SCENARIO = "reference_window_+75ns"
CSI_TIME_COLORS = {
    "brn_nin": "purple", "nu_mu": "blue", "antinu_mu": "green", "nu_e": "vermillion",
}


def read_csv(path):
    return np.genfromtxt(path, delimiter=",", names=True, dtype=None, encoding="utf-8-sig")


def edges_from_columns(low, high):
    np.testing.assert_allclose(low[1:], high[:-1], rtol=0, atol=1e-10)
    edges = np.r_[low, high[-1]]
    if np.any(np.diff(edges) <= 0):
        raise ValueError("Bin edges must be strictly increasing")
    return edges


def reference_stairs(ax, theme, edges, counts, label):
    ax.stairs(counts, edges, baseline=None, label=label, zorder=4, **theme.reference_style())


def binned_stack(ax, theme, edges, components):
    """Draw full-width opaque bins with the shared v4 fill, dividers and outline."""
    widths = np.diff(edges)
    positive = np.zeros_like(widths, dtype=float)
    negative = np.zeros_like(widths, dtype=float)
    for label, index, values in components:
        values = np.asarray(values)
        bottom = np.where(values >= 0, positive, negative)
        ax.bar(edges[:-1], values, width=widths, align="edge", bottom=bottom,
               zorder=2, **theme.bar_style(index, label=label))
        positive += np.maximum(values, 0)
        negative += np.minimum(values, 0)
    ax.stairs(positive + negative, edges, baseline=None, zorder=3,
              **theme.total_outline_style())


def error_points(ax, theme, x, y, yerr, label):
    ax.errorbar(x, y, yerr=yerr, zorder=5, label=label, **theme.data_style())


def legend(fig, axes, labels, columns):
    by_label = {}
    for ax in axes:
        handles, names = ax.get_legend_handles_labels()
        for handle, name in zip(handles, names):
            by_label.setdefault(name, handle)
    fig.legend([by_label[label] for label in labels], labels, loc="upper center",
               bbox_to_anchor=(.535, .99), ncol=columns)


def result_canvas(theme, layout, *, legend_rows=1):
    fig, axes = new_figure(layout, theme)
    legend_space = .53 if legend_rows == 1 else .71
    fig.subplots_adjust(left=.086, right=.974, bottom=.165, wspace=.26,
                        top=1 - legend_space / fig.get_figheight())
    return fig, axes


def spectrum(theme, title, xlabel, edges, signal, points, reference, *, ordinal=False):
    fig, (ax,) = result_canvas(theme, "double_single")
    signal_label = "SM CEvNS"
    binned_stack(ax, theme, edges, [(signal_label, 0, signal)])
    reference_counts, reference_label = reference
    reference_stairs(ax, theme, edges, reference_counts, reference_label)
    x, y, error, data_label = points
    error_points(ax, theme, x, y, error, data_label)
    errors = np.asarray(error)
    lower_error = errors if errors.ndim == 1 else errors[0]
    if np.any(y - lower_error < 0):
        ax.axhline(0, color=theme.cfg["colors"]["frame"], linewidth=.65)
    ax.set(xlabel=xlabel, ylabel="Events / bin", xlim=(edges[0], edges[-1]))
    ax.set_title(title)
    if ordinal:
        ax.set_xticks((edges[:-1] + edges[1:]) / 2, np.arange(1, len(edges)))
    style_axis(ax, theme, xkind="ordinal" if ordinal else "continuous")
    legend(fig, [ax], [signal_label, reference_label, data_label], 3)
    return fig


def conus(inputs, theme):
    z = read_csv(inputs / "conus_plus.csv")
    edges = edges_from_columns(z["low_eVee"], z["high_eVee"])
    points = ((edges[:-1] + edges[1:]) / 2, z["observed_excess"],
              [z["error_minus"], z["error_plus"]], "Observed excess")
    return spectrum(theme, "CONUS+ KKL Run 1", "Ionization energy [eVee]", edges,
                    z["work_events"], points, (z["reference_digitized"], "Digitized SM reference"))


def csi2017(inputs, theme):
    z = read_csv(inputs / "csi2017.csv")
    edges = edges_from_columns(z["low_PE"], z["high_PE"])
    points = (z["digitized_x_PE"], z["signed_residual"],
              [z["error_minus"], z["error_plus"]], "Digitized residual")
    return spectrum(theme, "COHERENT CsI2017", "Reconstructed photoelectrons [PE]",
                    edges, z["work_events"], points, (z["reference_local"], "Digitized signal reference"))


def ar(inputs, theme):
    z = read_csv(inputs / "ar2020.csv")
    edges = np.r_[z["bin_index"] - .5, z["bin_index"][-1] + .5]
    points = (z["bin_index"], z["legacy_observed"] - z["legacy_background"],
              z["legacy_mean_error"], "Legacy background-subtracted data")
    return spectrum(theme, "COHERENT Ar2020", "Ordered analysis bin", edges,
                    z["work_fine_events"], points, (z["released_CV_events"], "Released CV signal"),
                    ordinal=True)


def csi_time(inputs, theme):
    with np.load(inputs / "csi2021_time_components.npz", allow_pickle=False) as z:
        pe, time = z["pe_edges"], z["time_edges_us"]
        numu, nue, antinumu = z[f"{CSI_TIME_SCENARIO}_target_flavor_counts"].sum(axis=0)
        brn = z[f"{CSI_TIME_SCENARIO}_prior_posteff_BRN"]
        nin = z[f"{CSI_TIME_SCENARIO}_prior_posteff_NIN"]
        residual = z["C_raw"] - z["SS_derived"]
        components = [
            ("BRN + NIN", CSI_TIME_COLORS["brn_nin"], brn + nin),
            (r"$\nu_\mu$", CSI_TIME_COLORS["nu_mu"], numu),
            (r"$\bar\nu_\mu$", CSI_TIME_COLORS["antinu_mu"], antinumu),
            (r"$\nu_e$", CSI_TIME_COLORS["nu_e"], nue),
        ]
        panels = [
            (pe, "(a) CsI2021 PE projection", "Reconstructed photoelectrons [PE]",
             "Events / PE", 1, "PE", "PE_covariance"),
            (time, "(b) CsI2021 time projection (+75 ns)", r"Reconstructed time [$\mu$s]",
             r"Events / $\mu$s", 0, "time_us", "time_covariance"),
        ]
        fig, axes = result_canvas(theme, "double_1x2")
        reference_label, data_label = "Fig. 1 best fit", "Data − SSB"
        for ax, (edges, title, xlabel, ylabel, axis, paper_axis, covariance) in zip(axes, panels):
            widths = np.diff(edges)
            centers = (edges[:-1] + edges[1:]) / 2
            binned_stack(ax, theme, edges, [
                (label, index, counts.sum(axis=axis) / widths)
                for label, index, counts in components
            ])
            np.testing.assert_allclose(edges, z[f"paper_{paper_axis}_edges"], rtol=0, atol=1e-10)
            reference_stairs(ax, theme, edges, z[f"paper_{paper_axis}_total_density"], reference_label)
            error_points(ax, theme, centers, residual.sum(axis=axis) / widths,
                         np.sqrt(np.diag(z[covariance])) / widths, data_label)
            ax.axhline(0, color=theme.cfg["colors"]["frame"], linewidth=.65)
            ax.set(xlim=(edges[0], edges[-1]), xlabel=xlabel, ylabel=ylabel)
            ax.set_title(title)
            style_axis(ax, theme)
        legend(fig, axes, [label for label, _, _ in components] + [reference_label, data_label], 6)
    totals = {
        "scenario": CSI_TIME_SCENARIO,
        "background_mode": "prior_posteff",
        "signal_events": float((numu + nue + antinumu).sum()),
        "prompt_numu_events": float(numu.sum()),
        "BRN_events": float(brn.sum()),
        "NIN_events": float(nin.sum()),
    }
    return fig, totals


def poisson_errors(counts):
    alpha = 1 - .682689492137
    lo = np.zeros_like(counts, dtype=float)
    positive = counts > 0
    lo[positive] = .5 * chi2.ppf(alpha / 2, 2 * counts[positive])
    hi = .5 * chi2.ppf(1 - alpha / 2, 2 * counts + 2)
    return counts - lo, hi - counts


def solar_singlebin(inputs, theme):
    results = read_csv(inputs / "solar_singlebin.csv")
    sample_names = ("PandaX_paired", "PandaX_US2", "XENONnT")
    np.testing.assert_array_equal(results["sample"], sample_names)
    fig, axes = result_canvas(theme, "double_1x3")
    fig.subplots_adjust(bottom=.10)
    axes[0].set_ylabel("Signal events")
    signal_label = "SM (continuous acceptance)"
    reference_label = "Reference-input SM"
    data_label = "Experiment fitted signal"
    bar_edges = [.12, .61]
    for ax, row, title in zip(axes, results, ("PandaX paired", "PandaX US2", "XENONnT")):
        binned_stack(ax, theme, bar_edges, [(signal_label, 0, [row["continuous_acceptance"]])])
        reference_stairs(ax, theme, bar_edges, [row["reference_matched"]], reference_label)
        error_points(ax, theme, .80, row["experiment_fitted_signal"],
                     row["experiment_sigma_adopted"], data_label)
        ax.set(xlim=(0, 1), ylim=(0, None), xticks=[])
        ax.set_title(title)
        style_axis(ax, theme, xkind="category")
    legend(fig, axes, [signal_label, reference_label, data_label], 3)
    return fig


def solar_multibin(inputs, theme):
    fig, axes = result_canvas(theme, "double_1x2", legend_rows=2)
    panels = [
        ("pandax_multibin.csv", "(a) PandaX US2", r"Mean-mapped electrons $N_e$", False,
         [("cathode", "Cathode", 7), ("md", "MD", 4)]),
        ("xenonnt_multibin.csv", "(b) XENONnT SR0 + SR1", "Ordered cS2 bin", True,
         [("ac", "AC", 5), ("neutron", "Neutron", 6), ("er", "ER", 8)]),
    ]
    signal_label, reference_label, data_label = "SM CEvNS", "Reference fit total", "Observed events"
    for ax, (filename, title, xlabel, ordinal, backgrounds) in zip(axes, panels):
        z = read_csv(inputs / filename)
        edges = edges_from_columns(z["low"], z["high"])
        layers = [(label, index, z[key]) for key, label, index in backgrounds]
        binned_stack(ax, theme, edges, [*layers, (signal_label, 0, z["signal"])])
        reference_stairs(ax, theme, edges, z["reference_total"], reference_label)
        error_points(ax, theme, (edges[:-1] + edges[1:]) / 2, z["observed"],
                     poisson_errors(z["observed"]), data_label)
        ax.set(xlabel=xlabel, ylabel="Events / bin", xlim=(edges[0], edges[-1]), ylim=(0, None))
        ax.set_title(title)
        if ordinal:
            ax.set_xticks((edges[:-1] + edges[1:]) / 2, np.arange(1, len(edges)))
        style_axis(ax, theme, xkind="ordinal" if ordinal else "continuous")
    legend(fig, axes, [signal_label, "Cathode", "MD", "AC", "Neutron", "ER",
                       reference_label, data_label], 4)
    return fig


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-dir", required=True, type=Path)
    parser.add_argument("--output-dir", type=Path, default=Path(__file__).with_name("sm_figures"))
    args = parser.parse_args()
    inputs, output = args.input_dir, args.output_dir
    source_manifest = json.loads((inputs / "SOURCE_MANIFEST.json").read_text(encoding="utf-8"))
    sources = {name: source_manifest[name] for name in INPUT_FILES}
    for name, source in sources.items():
        if sha256(inputs / name) != source["sha256"]:
            raise ValueError(f"Frozen input changed: {name}")

    theme = load_theme()
    time_projections, time_totals = csi_time(inputs, theme)
    figures = {
        "SM_CONUS_Plus": conus(inputs, theme),
        "SM_CsI2021_Time_Projections": time_projections,
        "SM_Ar2020": ar(inputs, theme),
        "SM_SolarB8_Singlebin": solar_singlebin(inputs, theme),
        "SM_SolarB8_Multibin": solar_multibin(inputs, theme),
        "SM_CsI2017": csi2017(inputs, theme),
    }
    output.mkdir(parents=True, exist_ok=False)
    artifacts = {}
    for stem, fig in figures.items():
        for path in export(fig, output / stem, theme):
            artifacts[path.name] = sha256(path)
        plt.close(fig)

    theme_path = Path(__file__).with_name("themes") / "PAPER_THEME.json"
    record = {
        "theme_version": theme.cfg["version"],
        "theme_sha256": sha256(theme_path),
        "generator_sha256": sha256(Path(__file__)),
        "inputs": sources,
        "csi2021_time": time_totals,
        "artifacts_sha256": artifacts,
    }
    (output / "MANIFEST.json").write_text(json.dumps(record, ensure_ascii=False, indent=2) + "\n",
                                          encoding="utf-8")
    print(f"Exported {len(figures)} figures to {output}")


if __name__ == "__main__":
    main()
