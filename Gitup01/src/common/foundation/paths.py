"""Resource roots are explicit and independent of cwd and import depth."""
from pathlib import Path

def resource_root(root=None):
    """Resolve the explicit root, source data tree, or wheel resources."""
    if root is not None:
        return Path(root).resolve()
    package=Path(__file__).resolve().parents[1]
    source = package.parent
    project = source.parent
    if source.name == 'src' and (project / 'pyproject.toml').is_file():
        return project
    return package / '_data'

def responses_path(root=None):
    return resource_root(root)/'data/responses/responses_all.json'

def experiment_data_root(root=None):
    return resource_root(root)/'data/experiments'
