#!/usr/bin/env python3
"""Run source-bound controls for the real Algol 68 bootstrap."""

from pathlib import Path
import runpy

if __name__ == "__main__":
    runpy.run_path(str(Path(__file__).resolve().parents[1] / "lang/a68s/bootstrap.py"),
                   run_name="__main__")
