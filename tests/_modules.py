import importlib.util
import sys
from pathlib import Path
from types import ModuleType

ROOT = Path(__file__).resolve().parents[1] / "custom_components/dlink_anweb"


def load_module(name):
    package = "_dlink_anweb_tests"
    if package not in sys.modules:
        module = ModuleType(package)
        module.__path__ = [str(ROOT)]
        sys.modules[package] = module
    full_name = f"{package}.{name}"
    if full_name in sys.modules:
        return sys.modules[full_name]
    spec = importlib.util.spec_from_file_location(full_name, ROOT / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[full_name] = module
    spec.loader.exec_module(module)
    return module
