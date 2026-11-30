"""Place the published CsI2021 one- and two-dimensional statistics side by side."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import matplotlib

if __name__ == "__main__":
    matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np

from . import csi2021_results, csi2021_supplement
from .sm_results import sha256
from .themes import plot_template, theme_styles


STEM = "CsI2021_Statistics_1D_2D"
FIGURE_DIR = Path(__file__).resolve().with_name("csi2021_figures")


def make_figure(inputs, theme):
    base = inputs / "MANIFEST.json"
    supplement = inputs / "SUPPLEMENT_MANIFEST.json"
    one_d, two_d = (json.loads(path.read_text(encoding="utf-8")) for path in (base, supplement))
    curve_path = inputs / "plot_data.npz"
    plane_path = inputs / "supplement_data.npz"
    for path, manifest in ((curve_path, one_d), (plane_path, two_d)):
        if sha256(path) != manifest["artifacts_sha256"][path.name]:
            raise ValueError(f"Saved statistics hash mismatch: {path}")

    fig, (left, right) = plot_template.new_figure("double_1x2", theme)
    fig.subplots_adjust(left=.080, right=.979, bottom=.18, top=.73, wspace=.32)
    fig.suptitle("CsI2021 nine-bin energy likelihood", x=.53, y=.975,
                 fontsize=theme.cfg["typography"]["panel_title_pt"])
    with np.load(curve_path, allow_pickle=False) as profile, np.load(plane_path, allow_pickle=False) as plane:
        csi2021_results.draw_weak_angle(
            left, profile["sin2thetaW"], profile["delta_chi2"], one_d["weak_angle_profile"], theme,
        )
        nsi_handles, _ = csi2021_supplement.draw_nsi_plane(right, plane, two_d["nsi_plane"], theme)
    left.set_title("(a) Weak mixing angle")
    right.set_title("(b) Electron-flavor NSI")
    left.set_xticks([.16, .20, .24, .28, .32])
    for ax, handles in ((left, left.get_legend_handles_labels()[0]), (right, nsi_handles)):
        ax.legend(handles=handles, loc="lower center", bbox_to_anchor=(.5, 1.105), ncol=2)
    return fig, (base, supplement, curve_path, plane_path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-dir", type=Path, default=FIGURE_DIR)
    parser.add_argument("--output-dir", type=Path, default=FIGURE_DIR)
    args = parser.parse_args()
    manifest_file = args.output_dir / "STATISTICS_MANIFEST.json"
    if manifest_file.exists():
        raise FileExistsError(f"Choose a new output directory: {manifest_file}")

    theme = plot_template.load_theme()
    fig, inputs = make_figure(args.input_dir, theme)
    theme_file = Path(plot_template.__file__).with_name("PAPER_THEME.json")
    sources = (csi2021_results, csi2021_supplement, plot_template, theme_styles)
    paths = [Path(module.__file__) for module in sources]
    record = {
        "theme_version": theme.cfg["version"],
        "theme_sha256": sha256(theme_file),
        "inputs_sha256": {path.name: sha256(path) for path in inputs},
        "code_sha256": {path.name: sha256(path) for path in paths},
        "generator_sha256": sha256(Path(__file__)),
    }
    exports = plot_template.export(fig, args.output_dir / STEM, theme)
    plt.close(fig)
    record["artifacts_sha256"] = {path.name: sha256(path) for path in exports}
    manifest_file.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    print(f"Exported the CsI2021 statistics figure to {args.output_dir}")


if __name__ == "__main__":
    main()
