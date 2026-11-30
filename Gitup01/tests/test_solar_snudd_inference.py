"""The optional SNuDD scan consumes exact quadrature arrays with bound identity."""
import numpy as np
import pytest

from extensions.snudd.protocol import CARD, PIN, read, save, sha


@pytest.fixture
def scan_source(tmp_path, monkeypatch):
    numba = pytest.importorskip('numba', reason='SNuDD scan requires the optional Numba dependency')
    monkeypatch.setattr(numba.config, 'CACHE_DIR', str(tmp_path / 'numba'))
    from extensions.snudd.scan import ScanSource

    weights = np.zeros(1000)
    weights[[13, 411, 999]] = [.2, .3, .5]
    alpha = np.linspace(.01, .19, 1000)
    neutron_ratio = np.linspace(.25, .65, 1000)
    theta12, theta13 = .6, .15
    c12, s12 = np.cos(theta12), np.sin(theta12)
    c13, s13 = np.cos(theta13), np.sin(theta13)
    mixing = np.array([[c13*c12, c13*s12, s13],
                       [-s12, c12, 0.],
                       [-s13*c12, -s13*s12, c13]])
    archive = tmp_path / 'source.npz'
    np.savez(archive, radial_weights=weights, alpha_per_MeV=alpha,
             neutron_electron_ratio=neutron_ratio, cos2theta12=np.cos(2*theta12),
             sin2theta12=np.sin(2*theta12), c13_squared=c13**2, s13_squared=s13**2,
             U_PMNS=mixing)
    save(tmp_path / 'manifest.json', {
        'schema': 'snudd_ee_exact_source_arrays/1', 'software_commit': PIN,
        'input_card_sha256': sha(CARD), 'source_npz_sha256': sha(archive),
    })

    def load(**kwargs):
        return ScanSource(tmp_path, threads=numba.get_num_threads(), **kwargs)

    return load


def test_source_uses_original_weights_at_each_requested_energy(scan_source):
    source = scan_source()
    energy = np.array([.72103456789, 5.14285714285, 13.0000000003])
    u, d = .3, -.1
    arrays = source.arrays
    q = arrays['cos2theta12'] - energy[:, None] * arrays['alpha_per_MeV'] * (
        1 + (2*u+d) + arrays['neutron_electron_ratio'] * (u+2*d)
    )
    average = (q / np.hypot(q, arrays['sin2theta12'])) @ arrays['radial_weights']
    c, s = arrays['c13_squared'], arrays['s13_squared']
    expected = .5*c**2 * (1 + arrays['cos2theta12'] * average) + s**2
    rho = source.rho(energy, u, d)

    np.testing.assert_allclose(source.pee(energy, u, d), expected, atol=1e-13, rtol=0)
    np.testing.assert_allclose(rho[:, 0, 0].real, expected, atol=1e-13, rtol=0)
    np.testing.assert_allclose(np.trace(rho, axis1=-2, axis2=-1), 1., atol=1e-13, rtol=0)
    assert np.linalg.eigvalsh(rho).min() >= -1e-13

    fixed = scan_source(fixed_sm=True)
    np.testing.assert_array_equal(fixed.pee(energy, u, d), source.pee(energy, 0., 0.))
    assert np.max(abs(fixed.pee(energy) - expected)) > .01
    with pytest.raises(ValueError, match='fixed'):
        source.pee(energy, radial_order=16)


@pytest.mark.parametrize('field', ['input_card_sha256', 'source_npz_sha256'])
def test_source_manifest_rejects_identity_changes(scan_source, tmp_path, field):
    path = tmp_path / 'manifest.json'
    manifest = read(path)
    manifest[field] = '0' * 64
    save(path, manifest)
    with pytest.raises(ValueError, match='stale/corrupt/wrong-source'):
        scan_source()
