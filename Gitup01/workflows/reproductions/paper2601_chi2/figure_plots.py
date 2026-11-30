"""Render computed likelihood grids and cutoff intervals with paper theme v4."""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
from matplotlib.ticker import FixedLocator, FuncFormatter, MultipleLocator
import numpy as np

from analysis.visualization.themes.plot_template import export, load_theme, new_figure, style_axis


def operator_label(spec):
    dimension, index, quark = spec.key
    return rf"$\mathcal{{O}}_{{{index}}}^{{{dimension}{quark}}}$"


def cutoff_plot(output, groups, specs, rows, theme):
    fig, (ax,) = new_figure("double_single", theme)
    fig.subplots_adjust(left=.095, bottom=.18, right=.985, top=.84)
    lookup = {(row["group"], row["operator"]): row for row in rows}
    positions = np.arange(len(specs))
    width = .85 / len(groups)
    finite = [r["global_GeV"] for r in rows if r["global_GeV"] is not None]
    lower = min(.1, min(finite, default=1.) / 2)
    upper = max(1e5, max(finite, default=1.) * 1.2)
    colors = theme.cfg["colors"]
    handles = []
    control_drawn = False
    for i, group in enumerate(groups):
        style = theme.bar_style(group.color)
        style["edgecolor"] = colors[group.color]
        xx = positions + (i - (len(groups) - 1) / 2) * width
        for x, spec in zip(xx, specs):
            row = lookup[group.id, spec.name]
            height = row["global_GeV"]
            control = row["physical_status"] != "local_model"
            if height is None:
                ax.plot(x, lower * 1.4, marker="x", color=colors[group.color], markersize=4)
                continue
            ax.bar(x, height - lower, bottom=lower, width=width, **{
                **style, "hatch": "///" if control else style.get("hatch"),
            })
            control_drawn |= control
        handles.append(Patch(facecolor=style["color"], edgecolor=style["edgecolor"], label=group.label))
    if control_drawn:
        handles.append(Patch(facecolor="white", edgecolor=colors["ink"], hatch="///", label="Model control"))
    if len(finite) < len(rows):
        handles.append(Line2D([], [], color=colors["ink"], marker="x", linestyle="none", label="No finite bound"))
    ax.set(yscale="log", ylim=(lower, upper), xlim=(-.55, len(specs) - .45),
           ylabel=r"$\Lambda_{\mathrm{NSI}}$ (GeV)")
    ax.set_xticks(positions, [operator_label(spec) for spec in specs])
    ticks = [.3, 1, 3, 10, 30, 100, 300, 1000, 10000, 100000]
    ax.yaxis.set_major_locator(FixedLocator(ticks))
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: rf"$10^{{{int(np.log10(v))}}}$" if v in [100, 1000, 10000, 100000] else f"{v:g}"))
    ax.set_title(r"90% C.L. single-operator bounds ($\Delta\chi^2=2.71$, $|C_a^d|=1$)", pad=5)
    style_axis(ax, theme, xkind="category")
    fig.legend(handles=handles, loc="upper center", bbox_to_anchor=(.54, .985), ncol=min(4, len(handles)))
    export(fig, output / "Fig3_Cutoff_Scales", theme)
    plt.close(fig)


def vector_plot(output, groups, fits, theme):
    fig, (ax,) = new_figure("double_single", theme)
    fig.subplots_adjust(left=.12, bottom=.15, right=.69, top=.90)
    colors = theme.cfg["colors"]
    handles = []
    line_styles = ("solid", "dashed", "dashdot", "dotted")
    for i, group in enumerate(groups):
        fit = fits[group.id]
        view = fit["views"]["paper_window"]
        surface = view["arrays"]
        x, y = surface["x"], surface["y"]
        level = fit["threshold"]
        linestyle = line_styles[i % len(line_styles)]
        color = colors[group.color]
        if np.any(surface["allowed_90"]):
            ax.contourf(x, y, surface["delta_chi2"], levels=[-np.inf, level],
                        colors=[color], alpha=theme.cfg["fills"]["contour_alpha"])
        for path in view["paths"]:
            ax.plot(*np.asarray(path["coordinates"]).T, color=color, linestyle=linestyle, linewidth=.95)
        handles.append(Line2D([], [], color=color, linestyle=linestyle, label=group.label))
    ax.plot(0, 0, "+", color=colors["ink"], markersize=7, markeredgewidth=1)
    handles.append(Line2D([], [], color=colors["ink"], marker="+", linestyle="none", label="SM (0, 0)"))
    ax.set(xlim=(-1, 1), ylim=(-1, 1), aspect="equal",
           xlabel=r"$\epsilon_{ee}^{uV}$", ylabel=r"$\epsilon_{ee}^{dV}$")
    ax.xaxis.set_major_locator(MultipleLocator(.25))
    ax.yaxis.set_major_locator(MultipleLocator(.25))
    ax.set_title(r"90% C.L. allowed regions ($\Delta\chi^2=4.61$)")
    style_axis(ax, theme, grid=False)
    ax.legend(handles=handles, loc="upper left", bbox_to_anchor=(1.04, 1.))
    export(fig, output / "Fig4_Vector_NSI", theme)
    plt.close(fig)
