"""Load a local/generator/*.py module by file path under a unique module name.

generator/ is not a package and its modules have generic names, so it is never put on
sys.path from here; each module is loaded once per path and registered under a private name.
"""
import importlib.util
import sys
from pathlib import Path

from ..config import find_repo_root

DEFAULT_ROOT = find_repo_root()
_CACHE: dict[str, object] = {}


def load_generator_module(root: Path, name: str):
    path = (Path(root) / "local" / "generator" / f"{name}.py").resolve()
    key = str(path)
    if key in _CACHE:
        return _CACHE[key]
    mod_name = f"erp_generator_{name}_{len(_CACHE)}"
    spec = importlib.util.spec_from_file_location(mod_name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[mod_name] = module
    try:
        spec.loader.exec_module(module)
    except BaseException:
        sys.modules.pop(mod_name, None)
        raise
    _CACHE[key] = module
    return module
