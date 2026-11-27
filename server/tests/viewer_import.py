"""Load local/viewer/server.py under a unique module name (avoids clash with the server package)."""
import importlib.util
import sys
from pathlib import Path

_NAME = "viewer_server"
_PATH = Path(__file__).resolve().parents[2] / "local" / "viewer" / "server.py"


def load_viewer_server():
    # viewer/server.py adds generator/ to sys.path itself, so no path setup is needed here.
    if _NAME in sys.modules:
        return sys.modules[_NAME]
    spec = importlib.util.spec_from_file_location(_NAME, _PATH)
    module = importlib.util.module_from_spec(spec)
    sys.modules[_NAME] = module
    try:
        spec.loader.exec_module(module)
    except BaseException:
        sys.modules.pop(_NAME, None)
        raise
    return module
