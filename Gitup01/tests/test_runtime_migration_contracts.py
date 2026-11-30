"""Dataset lifecycle, legacy API compatibility and the current audit CLI."""
import json
import subprocess
import sys
from dataclasses import replace
from pathlib import Path

import pytest

from experiments.catalog import (
    ArchivedExperimentError, BUILTIN_CATALOG, ExperimentCatalog, SpecOnlyExperimentError,
)
from experiments.loader import load_experiment

ROOT = Path(__file__).resolve().parents[1]


def test_explicit_definition_cannot_bypass_lifecycle_and_custom_aliases_work():
    base = BUILTIN_CATALOG.definition("CsI2021")
    catalog = ExperimentCatalog(builtins=False)
    for name, status in [("Archived", "archived"), ("Spec", "spec_only")]:
        catalog.register(name, replace(base, dataset_id=name), status=status)
    catalog.register(base.dataset_id, base, aliases=("live",))
    assert load_experiment("live", registry=catalog, resources=ROOT,
                           definition=catalog.definition("live")).dataset_id == base.dataset_id
    for name, error in [("Archived", ArchivedExperimentError), ("Spec", SpecOnlyExperimentError)]:
        with pytest.raises(error):
            load_experiment(name, registry=catalog, resources=ROOT,
                            definition=catalog.manifest_entry(name).definition)
    catalog.unregister("live")
    assert catalog.ids() == ()
    with pytest.raises(KeyError):
        catalog.canonical_id("live")


def test_manifest_definition_id_alias_and_default_set_are_preserved():
    from experiments.manifest import BUILTIN_MANIFEST, VALID_STATUSES

    assert tuple(entry.dataset_id for entry in BUILTIN_MANIFEST if entry.status == "active") == BUILTIN_CATALOG.ids()
    assert {entry.status for entry in BUILTIN_MANIFEST} <= set(VALID_STATUSES)
    assert BUILTIN_CATALOG.ids() == ("CsI2021", "CsI2017", "Ar2020")
    assert BUILTIN_CATALOG.archived_ids() == BUILTIN_CATALOG.spec_only_ids() == ()
    for entry in BUILTIN_MANIFEST:
        assert BUILTIN_CATALOG.definition(entry.aliases[0]).dataset_id == entry.dataset_id
    with pytest.raises(RuntimeError, match="manifest-owned"):
        BUILTIN_CATALOG.unregister("CsI2021")


@pytest.mark.parametrize("status,error", [("archived", ArchivedExperimentError),
                                         ("spec_only", SpecOnlyExperimentError)])
def test_legacy_views_follow_catalog_without_a_second_active_set(monkeypatch, status, error):
    from experiments.registry import (
        EXPERIMENT_REGISTRY, EXPERIMENT_SLOW_COUNT_REGISTRY, get_experiment,
        get_slow_count_function, list_experiments,
    )
    saved_loader = EXPERIMENT_REGISTRY["CsI2021"]
    monkeypatch.setitem(BUILTIN_CATALOG._statuses, "CsI2021", status)
    assert "CsI2021" not in tuple(EXPERIMENT_REGISTRY)
    assert "CsI2021" not in tuple(EXPERIMENT_SLOW_COUNT_REGISTRY)
    assert list_experiments(include_specs=False) == BUILTIN_CATALOG.ids()
    for action in [lambda: get_experiment("csi2021"),
                   lambda: get_slow_count_function("CsI2021"), saved_loader]:
        with pytest.raises(error):
            action()
    assert isinstance(get_experiment("Ar2020"), dict)


def test_dataset_audit_cli_reads_explicit_root_from_external_cwd(tmp_path):
    runner = (
        "import sys; sys.path.insert(0, sys.argv[1]); "
        "from experiments.cli import main; raise SystemExit(main(sys.argv[2:]))"
    )
    managed = tmp_path / "managed"
    registry = managed / "src/experiments/dataset_registry.json"
    registry.parent.mkdir(parents=True)
    registry.write_text(json.dumps({
        "schema_version": 1, "core_api_version": 1, "datasets": [],
    }), encoding="utf-8")
    result = subprocess.run([
        sys.executable, "-I", "-B", "-X", "utf8", "-c", runner, str(ROOT / "src"),
        "datasets", "--root", str(managed), "audit",
    ], cwd=tmp_path, capture_output=True, text=True, encoding="utf-8", timeout=60)
    assert result.returncode == 0, result.stderr + result.stdout
    report = json.loads(result.stdout)
    assert report["status"] == "PASS"
    assert report["errors"] == []
    assert report["active_ids"] == [] and report["dataset_count"] == 0


@pytest.mark.parametrize("status,error", [("archived", ArchivedExperimentError),
                                         ("spec_only", SpecOnlyExperimentError)])
def test_engine_compatibility_exports_reject_inactive_ids(monkeypatch, status, error):
    from experiments.prediction import engine
    monkeypatch.setitem(BUILTIN_CATALOG._statuses, "CsI2021", status)
    with pytest.raises(error):
        engine.slow_counts_csi2021("never-read.json")
    with pytest.raises(error):
        engine.build_fast_kernel_csi2021("never-read.json")


def test_archive_real_builtin_keeps_other_experiments_predicting_and_evaluating(monkeypatch):
    import numpy as np
    from experiments.registry import get_experiment, list_experiments
    from experiments.runtime import predict_experiment, evaluate_experiment
    from experiments.selection import AnalysisSelection
    baseline = {}
    for dataset in ("CsI2017", "Ar2020"):
        exp = load_experiment(dataset, resources=ROOT)
        numerics = {"n_enu": 8} if dataset == "CsI2017" else {"n_er": 4, "n_enu": 8, "n_pe_bin": 3}
        prediction = predict_experiment(exp, numerics=numerics)
        baseline[dataset] = (prediction.counts, evaluate_experiment(exp, prediction).chi2, numerics)
    monkeypatch.setitem(BUILTIN_CATALOG._statuses, "CsI2021", "archived")
    assert list_experiments(include_specs=False) == ("CsI2017", "Ar2020")
    assert "CsI2021" not in list_experiments(include_specs=True)
    for action in [lambda: get_experiment("CsI2021"),
                   lambda: AnalysisSelection.from_mapping({"datasets": [{"id": "CsI2021", "enabled": False}]})]:
        with pytest.raises(ArchivedExperimentError):
            action()
    for dataset, (counts, chi2, numerics) in baseline.items():
        assert isinstance(get_experiment(dataset), dict)
        exp = load_experiment(dataset, resources=ROOT)
        prediction = predict_experiment(exp, numerics=numerics)
        np.testing.assert_array_equal(prediction.counts, counts)
        assert evaluate_experiment(exp, prediction).chi2 == chi2
