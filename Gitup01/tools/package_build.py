"""Bundle the current registry's active data packages into common/_data."""
import json
from pathlib import Path
import shutil

from setuptools.command.build_py import build_py
from setuptools.command.sdist import sdist


PACKAGE_FILES = {"experiment.input.yaml", "experiment.resources.npz", "experiment.physics.md"}
DATA_FILES = (Path("data/resource_manifest.json"), Path("data/responses/responses_all.json"))


def resource_paths(root):
    registry = json.loads((root / "src/experiments/dataset_registry.json").read_text(encoding="utf-8"))
    yield from DATA_FILES
    for entry in registry["datasets"]:
        if not entry["installed"] or entry["status"] != "active":
            continue
        paths = [Path(item["path"]) for item in entry["owned_files"] if Path(item["path"]).name in PACKAGE_FILES]
        if not paths:
            continue
        if {path.name for path in paths} != PACKAGE_FILES or len({path.parent for path in paths}) != 1:
            raise ValueError(f"Incomplete formal package: {entry['dataset_id']}")
        yield from paths


class BuildWithDatasetPackages(build_py):
    def run(self):
        super().run()
        root = Path(__file__).resolve().parents[1]
        for path in resource_paths(root):
            target = Path(self.build_lib) / "common" / "_data" / path
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(root / path, target)


class SdistWithDatasetPackages(sdist):
    def make_distribution(self):
        root = Path(__file__).resolve().parents[1]
        for path in resource_paths(root):
            if not (root / path).is_file():
                raise FileNotFoundError(root / path)
        super().make_distribution()
