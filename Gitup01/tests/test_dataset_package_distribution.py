"""Formal file ownership, export integrity, and current upload rules."""
from pathlib import Path
import hashlib
import shutil
import subprocess
import pytest

from experiments.management import export_package, read_package
from experiments.registry_io import read_registry

ROOT=Path(__file__).resolve().parents[1]


@pytest.mark.parametrize('sid',['CsI2021','CsI2017','Ar2020'])
def test_package_export_owns_all_three_files_with_hashes(tmp_path,sid):
    registry=read_registry(ROOT)
    entry=next(e for e in registry['datasets'] if e['dataset_id']==sid)
    names={'experiment.input.yaml','experiment.resources.npz','experiment.physics.md'}
    records=[r for r in entry['owned_files'] if Path(r['path']).name in names]
    assert len(records)==3
    for record in records:
        assert record['sha256']==hashlib.sha256((ROOT/record['path']).read_bytes()).hexdigest()
        assert record['runtime_required'] == (not record['path'].endswith('physics.md'))
    result=export_package(ROOT,sid,tmp_path/'dataset.zip')
    manifest,files,_=read_package(result['package'])
    assert names <= {Path(k).name for k in files}
    assert {r['resource_id'] for r in manifest['resources']}=={'package_input','package_arrays'}


@pytest.fixture(scope='module')
def ignore_repository(tmp_path_factory):
    root = tmp_path_factory.mktemp('gitignore')
    subprocess.run(['git', 'init', '--quiet', '--template='], cwd=root, check=True)
    shutil.copyfile(ROOT / '.gitignore', root / '.gitignore')
    return root


@pytest.mark.parametrize('base', ['data/experiments/COHERENT_CsI/CsI2021/',
                                  'data/experiments/COHERENT_CsI/CsI2017/',
                                  'data/experiments/COHERENT_Ar/Ar2020/'])
def test_formal_files_and_dataset_tables_are_publishable(base, ignore_repository):
    command = ['git', '-c', 'core.excludesFile=' + str(ignore_repository / 'no-global-ignore'),
               'check-ignore', '--no-index']
    for name in ('experiment.input.yaml', 'experiment.resources.npz', 'experiment.physics.md',
                 'statistics/observations.csv'):
        result = subprocess.run([*command, base + name], cwd=ignore_repository, capture_output=True)
        assert result.returncode == 1, result.stderr


def test_local_reference_data_and_generated_outputs_are_ignored(ignore_repository):
    command = ['git', '-c', 'core.excludesFile=' + str(ignore_repository / 'no-global-ignore'),
               'check-ignore', '--no-index']
    for path in ('data/benchmarks/solar_b8_reference_2601_19883/points.csv',
                 'outputs/analysis/prediction.npz'):
        result = subprocess.run([*command, path], cwd=ignore_repository, capture_output=True)
        assert result.returncode == 0, result.stderr
