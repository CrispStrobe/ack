#!/usr/bin/env python3
"""Build and boot an ACK microbit1 image in QEMU."""

import runpy
from pathlib import Path

if __name__ == "__main__":
    harness = runpy.run_path(str(Path(__file__).resolve().parents[1] / "cortex-m/run-tests.py"))
    raise SystemExit(harness["main"]("microbit1"))
