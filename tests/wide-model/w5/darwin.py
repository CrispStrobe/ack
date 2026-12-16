"""Load the same syntax adapter used by the staged driver."""
import importlib.util
from pathlib import Path

DARWIN = Path(__file__).resolve().parents[3] / 'plat/osxarm64'
spec = importlib.util.spec_from_file_location('ack_darwin', DARWIN / 'darwin.py')
assert spec is not None and spec.loader is not None
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
macho_syntax = module.macho_syntax