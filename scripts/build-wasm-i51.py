#!/usr/bin/env python3
"""Compatibility entrypoint for the canonical ACK WebAssembly package.

The default output remains .obj/wasm-i51/package. It now contains the complete
canonical target catalog, including i51.html, ack-i51.mjs and i51-worker.mjs.
Use canonical --targets to request a smaller package; all compiler stages,
filesystem, manifest, provenance and offline inventory use build-wasm.py.

--skip-native is intentionally rejected: the canonical build must re-export
and identify its native installation. Existing native object caching still
avoids recompiling unchanged inputs when the option is omitted.
"""

import argparse
import importlib.util
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
_spec = importlib.util.spec_from_file_location("canonical_build_wasm", HERE / "build-wasm.py")
bw = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(bw)


def main(argv=None):
    arguments = list(sys.argv[1:] if argv is None else argv)
    if any(arg == "--skip-native" or arg.startswith("--skip-native=") for arg in arguments):
        argparse.ArgumentParser(description=__doc__).error(
            "--skip-native cannot preserve canonical native provenance; omit it. "
            "The canonical build re-exports its installation while reusing native object caches.")
    if "--help" in arguments or "-h" in arguments:
        print(__doc__)
    return bw.main(["--output", ".obj/wasm-i51/package", *arguments])


if __name__ == "__main__":
    sys.exit(main())
