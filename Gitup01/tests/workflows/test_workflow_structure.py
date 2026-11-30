"""Workflow invariants and adverse edits, without runtime/physics imports."""
import copy
import hashlib
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

from jsonschema import Draft202012Validator

REPO = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location('workflow_validator', REPO / 'workflows/cevns-pyeft/qa/validate_skill_pack.py')
validator = importlib.util.module_from_spec(spec)
spec.loader.exec_module(validator)


class WorkflowStructureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = validator.read_json(REPO / 'workflows/catalog.yaml')
        cls.routes = validator.read_json(REPO / validator.PROJECT / 'router/routes.yaml')
        cls.definitions = {}
        for path in (REPO / validator.PROJECT / 'definitions').glob('*/WORKFLOW.md'):
            meta = validator.definition_metadata(path)
            workflow_id = meta['workflow_id']
            if workflow_id in cls.definitions:
                raise ValueError(f'duplicate workflow ID: {workflow_id}')
            cls.definitions[workflow_id] = (path, meta)

    def test_current_catalog_and_routes_are_valid(self):
        self.assertEqual(validator.check_catalog(REPO, self.catalog), [])
        self.assertEqual(validator.check_routes(REPO, self.catalog, self.routes, self.definitions), [])

    def test_request_schema_uses_the_authoritative_route_kinds(self):
        schema = validator.read_json(REPO / 'workflows/_shared/schemas/request.schema.yaml')
        kinds = {route['request_kind'] for route in self.routes['routes']}
        fields = schema['properties']
        self.assertEqual(set(fields['request_kind']['enum']), kinds)
        self.assertEqual(set(fields['supporting_routes']['items']['enum']), kinds)
        Draft202012Validator(schema).validate({
            'request_kind': 'repository_maintenance',
            'request_text': 'maintain README after cleanup',
            'supporting_routes': ['repository_maintenance'],
        })

    def test_duplicate_identity(self):
        bad = copy.deepcopy(self.catalog)
        bad['skills'].append(copy.deepcopy(bad['skills'][0]))
        self.assertTrue(any('duplicate/missing ID' in e for e in validator.check_catalog(REPO, bad)))

    def test_path_escape(self):
        bad = copy.deepcopy(self.catalog)
        bad['skills'][0]['path'] = '../AGENTS.md'
        self.assertTrue(any('escapes workflows' in e for e in validator.check_catalog(REPO, bad)))

    def test_unregistered_skill(self):
        bad = copy.deepcopy(self.catalog)
        bad['skills'].pop()
        self.assertTrue(any('unregistered' in e for e in validator.check_catalog(REPO, bad)))

    def test_phase_mapping(self):
        bad = copy.deepcopy(self.catalog)
        phases = [e for e in bad['skills'] if e.get('phase')]
        phases[0]['phase'] = phases[1]['phase']
        self.assertTrue(any(e.startswith('phase:') for e in validator.check_catalog(REPO, bad)))

    def test_unknown_route_target(self):
        bad = copy.deepcopy(self.routes)
        bad['routes'][0]['workflow'] = 'cevns.nonexistent'
        self.assertTrue(any('workflow target' in e for e in validator.check_routes(REPO, self.catalog, bad, self.definitions)))

    def test_name_only_onboarding(self):
        bad = copy.deepcopy(self.routes)
        bad['intent_contract']['experiment_name_alone_selects_onboarding'] = True
        self.assertTrue(any('experiment name' in e for e in validator.check_routes(REPO, self.catalog, bad, self.definitions)))

    def test_alias_collision(self):
        bad = copy.deepcopy(self.routes)
        bad['routes'][0]['aliases'].append(bad['routes'][1]['request_kind'])
        self.assertTrue(any('alias collision' in e for e in validator.check_routes(REPO, self.catalog, bad, self.definitions)))

    def test_unknown_workflow_skill(self):
        bad = copy.deepcopy(self.definitions)
        next(iter(bad.values()))[1]['skills'].append('cevns.physics.unimplemented')
        self.assertTrue(any('unknown Skill' in e for e in validator.check_routes(REPO, self.catalog, self.routes, bad)))

    def test_cycles_and_missing_handoffs(self):
        self.assertTrue(any('cycle' in e for e in validator.graph_errors({'a': ['b'], 'b': ['a']}, 'workflow')))
        self.assertTrue(any('unknown target' in e for e in validator.graph_errors({'a': ['missing']}, 'workflow')))

    def test_master_recursive_dispatch(self):
        bad = copy.deepcopy(self.definitions)
        next(iter(bad.values()))[1]['skills'].append('cevns.router.experiment')
        self.assertTrue(any('recursive dispatch' in e for e in validator.check_routes(REPO, self.catalog, self.routes, bad)))

    def test_broken_link_and_stale_path(self):
        with tempfile.TemporaryDirectory(prefix='workflow-check-') as folder:
            root = Path(folder)
            doc = root / 'example.md'
            doc.write_text('[missing](absent.md)\nworkflows/experiment-integration/skills/x/SKILL.md\n', 'utf-8')
            errors = validator.check_links(root, [doc], {'retained_paths': []})
            self.assertTrue(any(e.startswith('link:') for e in errors))
            self.assertTrue(any('stale active' in e for e in errors))

    def test_duplicate_record_keys(self):
        with tempfile.TemporaryDirectory(prefix='workflow-json-') as folder:
            path = Path(folder) / 'bad.yaml'
            path.write_text('{"skills": [], "skills": []}', 'utf-8')
            with self.assertRaises(ValueError):
                validator.read_json(path)

    def test_protected_fingerprints_detect_edits_deletions_and_additions(self):
        with tempfile.TemporaryDirectory(prefix='workflow-protection-') as folder:
            root = Path(folder)
            source = root / 'src/model.py'
            source.parent.mkdir()
            source.write_bytes(b'original')
            config = root / validator.CONFIG / 'PROTECTED_FILES.json'
            config.parent.mkdir(parents=True)
            config.write_text(json.dumps({'files': {
                'src/model.py': hashlib.sha256(b'original').hexdigest(),
            }}), encoding='utf-8')
            self.assertEqual(validator.protected_errors(root), [])

            source.write_bytes(b'changed')
            self.assertEqual(validator.protected_errors(root), ['protected: changed src/model.py'])
            source.unlink()
            extra = root / 'src/extra.py'
            extra.touch()
            self.assertCountEqual(validator.protected_errors(root), [
                'protected: missing src/model.py',
                f'protected: unexpected addition {extra.relative_to(root)}',
            ])

            config.unlink()
            with self.assertRaises(FileNotFoundError):
                validator.protected_errors(root)


if __name__ == '__main__':
    unittest.main()
