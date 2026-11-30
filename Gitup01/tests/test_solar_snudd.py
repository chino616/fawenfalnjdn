"""SNuDD host contracts exercised with temporary density packets."""
import sys
from types import SimpleNamespace

import numpy as np
import pytest

from common.contracts import IncidentStateBatch
from experiments.solar_nsi import load_solar_nsi
from extensions.snudd import state as external
from extensions.snudd.export_rho import model_parameters
from extensions.snudd.protocol import PIN, identity, load_packet, packet_key, save, sha, validate_rho
from physics.theory.li2026.ee_vector_nsi import nsi_point


@pytest.fixture
def packet(tmp_path, monkeypatch):
    card = tmp_path / 'input.json'
    producer = tmp_path / 'producer.py'
    producer.write_text('# synthetic producer identity\n', encoding='utf-8')
    save(card, {'producer_files': {producer.name: sha(producer)}})
    monkeypatch.setattr(external, 'CARD', card)
    monkeypatch.setattr(external, 'ROOT', tmp_path)

    energy = np.array([1., 3., 7., 13.])
    u, d = .3, -.1
    vector = np.sqrt([.5, .3, .2]) * np.array([1., 1j, -1.])
    pure = np.outer(vector, vector.conj())
    purity = np.linspace(.4, .7, len(energy))[:, None, None]
    rho = purity * pure + (1 - purity) * np.eye(3) / 3

    source = external.ExternalSolarState(tmp_path / 'outputs/external/solar_rho_snudd/test', sha(card))
    expected = identity(energy, u, d, source.card_sha256)
    directory = source.cache_root / packet_key(expected)
    directory.mkdir(parents=True)
    np.savez(directory / 'rho.npz', E_MeV=energy, rho_flavour=rho, pee=rho[:, 0, 0].real)
    save(directory / 'manifest.json', {
        'input_identity': expected, 'software_commit': PIN,
        'rho_npz_sha256': sha(directory / 'rho.npz'),
    })

    def unexpected_export(*args, **kwargs):
        pytest.fail('a stored packet must serve the exact energies without a worker')

    monkeypatch.setattr(external, 'subprocess', SimpleNamespace(run=unexpected_export))
    return source, directory, energy, rho, u, d


@pytest.mark.parametrize('u,d', [(0., 0.), (.3, -.1), (-.4, .6), (0., .178), (-17.2630015148, 15.6767532884)])
def test_quark_nucleon_mapping_has_correct_sign_and_scale(u, d):
    matrix, eta, phi = model_parameters(u, d)
    scale = matrix[0, 0]
    p = scale * np.sqrt(5) * np.cos(eta) * np.cos(phi)
    n = scale * np.sqrt(5) * np.sin(eta)
    np.testing.assert_allclose([p, n], [2*u+d, u+2*d], rtol=1e-13, atol=1e-13)
    assert phi == 0 and np.array_equal(matrix[1:], np.zeros((2, 3)))


def test_full_packet_and_exact_subset_keep_complex_coherences(packet):
    source, _, energy, rho, u, d = packet
    source.prefetch(energy, [(u, d)])
    np.testing.assert_array_equal(source.full_rho(energy, u, d), rho)
    np.testing.assert_array_equal(source.full_rho(energy[::2], u, d), rho[::2])
    assert np.max(abs(rho[:, 0, 1])) > .01
    assert not any(name == 'snudd' or name.startswith('snudd.') for name in sys.modules)


def test_ee_projection_keeps_the_exact_probability_and_rejects_radial_override(packet):
    source, _, energy, rho, u, d = packet
    source.prefetch(energy, [(u, d)])
    projected = source(energy[::2], parameters=nsi_point(u, d).state)
    expected = np.zeros((2, 3, 3))
    expected[:, 0, 0] = rho[::2, 0, 0].real
    expected[:, 1, 1] = expected[:, 2, 2] = (1 - expected[:, 0, 0]) / 2
    np.testing.assert_array_equal(projected.rho, expected)
    with pytest.raises(ValueError, match='radial'):
        source.pee(energy, u, d, radial_order=16)


def test_full_density_and_ee_projection_give_same_cross_section(packet):
    source, _, energy, rho, u, d = packet
    point = nsi_point(u, d)
    source.prefetch(energy, [(u, d)])
    experiment = load_solar_nsi('PandaX_US2')
    interaction = experiment.model.interaction
    arguments = dict(target=experiment.model.targets.isotopes[3], energy_MeV=energy,
                     recoil_keV=.5, parameters=point)
    full_state = IncidentStateBatch(energy, rho, 'nu', 'synthetic_full_density')
    reference = interaction._legacy.dsigma_dT(incident_state=full_state, **arguments)
    projected = interaction.dsigma_dT(
        incident_state=source(energy, parameters=point.state), **arguments,
    )
    assert np.any(reference.values_cm2_per_keV > 0)
    np.testing.assert_allclose(projected.values_cm2_per_keV, reference.values_cm2_per_keV,
                               rtol=1e-11, atol=0)


def test_packet_rejects_wrong_grid_couplings_and_content(packet):
    source, directory, energy, rho, u, d = packet
    card_sha = source.card_sha256
    for wrong in (identity(energy[::2], u, d, card_sha),
                  identity(energy, -u, d, card_sha)):
        with pytest.raises(ValueError, match='wrong NSI/energy'):
            load_packet(directory, wrong)

    changed = rho.copy()
    changed[0, 0, 0] += .01
    np.savez(directory / 'rho.npz', E_MeV=energy,
             rho_flavour=changed, pee=changed[:, 0, 0].real)
    with pytest.raises(ValueError, match='corrupt'):
        load_packet(directory, identity(energy, u, d, card_sha))


def test_state_rejects_changed_producer_before_using_a_packet(packet):
    source, _, energy, _, u, d = packet
    source.prefetch(energy, [(u, d)])
    (external.ROOT / 'producer.py').write_text('# changed\n', encoding='utf-8')
    with pytest.raises(ValueError, match='rho producer changed'):
        source.full_rho(energy, u, d)


def test_unphysical_states_and_nonfinite_inputs_rejected():
    with pytest.raises(ValueError, match='trace-one'):
        validate_rho([1.], np.zeros((1, 3, 3)))
    with pytest.raises(ValueError, match='PSD'):
        validate_rho([1.], np.array([np.diag([-1., 1., 1.])]))
    with pytest.raises(ValueError, match='finite'):
        model_parameters(np.nan, 0.)
