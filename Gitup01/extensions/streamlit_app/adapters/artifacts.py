"""Read and export the numerical results behind Streamlit plots."""
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
import json

import numpy as np
import pandas as pd

from analysis.statistics.scans import Scan2DResult
from .kernels import fresh_directory


def png_bytes(figure):
    content = BytesIO()
    figure.savefig(content, format="png", dpi=180, bbox_inches="tight")
    return content.getvalue()


def csv_bytes(frame):
    return frame.to_csv(index=False).encode("utf-8")


def json_text(data):
    return json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False)


def save_bundle(root, label, files):
    destination = fresh_directory(root, label)
    with TemporaryDirectory(prefix=".writing-", dir=root) as temporary:
        staging = Path(temporary) / "bundle"
        staging.mkdir()
        for name, content in files.items():
            (staging / name).write_bytes(content.encode("utf-8") if isinstance(content, str) else content)
        staging.rename(destination)
    return destination


def plane_table(result):
    x, y = np.meshgrid(result.x_values, result.y_values)
    return pd.DataFrame({
        "x": x.ravel(), "y": y.ravel(), "chi2": result.chi2_grid.ravel(), "delta_chi2": result.dchi2_grid.ravel(),
    })


def plane_files(result, metadata, figure):
    arrays = BytesIO()
    np.savez_compressed(arrays, x_values=result.x_values, y_values=result.y_values,
                        chi2_grid=result.chi2_grid, dchi2_grid=result.dchi2_grid)
    return {"plane.npz": arrays.getvalue(), "plane.csv": csv_bytes(plane_table(result)),
            "plane.json": json_text(metadata), "contours.png": png_bytes(figure)}


def read_plane(path):
    path = Path(path).expanduser()
    if path.suffix == ".json":
        metadata_path = path
        if path.name.endswith("_2d_chi2_summary.json"):
            path = path.with_name(path.name.removesuffix("_summary.json") + "_arrays.npz")
        else:
            path = path.with_suffix(".npz")
    else:
        metadata_path = path.with_suffix(".json")
        if path.name.endswith("_2d_chi2_arrays.npz"):
            metadata_path = path.with_name(path.name.removesuffix("_arrays.npz") + "_summary.json")
    metadata = json.loads(metadata_path.read_text(encoding="utf-8")) if metadata_path.is_file() else {}
    with np.load(path, allow_pickle=False) as arrays:
        x, y, chi2 = (np.asarray(arrays[key], dtype=float) for key in ("x_values", "y_values", "chi2_grid"))
    if (x.ndim != 1 or y.ndim != 1 or min(x.size, y.size) < 2 or chi2.shape != (y.size, x.size)
            or not all(np.all(np.isfinite(a)) for a in (x, y, chi2))
            or np.any(np.diff(x) <= 0) or np.any(np.diff(y) <= 0)):
        raise ValueError("Invalid saved axes or χ² grid")
    row, column = np.unravel_index(np.argmin(chi2), chi2.shape)
    minimum = float(chi2[row, column])
    result = Scan2DResult(x, y, chi2, chi2 - minimum, float(x[column]), float(y[row]), minimum)
    metadata.setdefault("label", path.stem)
    metadata.setdefault("axes", [metadata.get("axis_label_x", "x"), metadata.get("axis_label_y", "y")])
    return result, metadata
