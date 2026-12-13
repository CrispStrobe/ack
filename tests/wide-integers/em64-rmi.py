#!/usr/bin/env python3
"""Qualify full EM signed remainder on EM22, EM24 and EM44."""

from pathlib import Path
import runpy

if __name__ == "__main__":
    raise SystemExit(runpy.run_path(str(Path(__file__).with_name("em64-dvi.py")))["main"]("rmi"))
