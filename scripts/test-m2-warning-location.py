#!/usr/bin/env python3
"""Check file and line attribution for unused Modula-2 declarations."""

import argparse
import os
from pathlib import Path
import subprocess
import tempfile


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--staging", type=Path, required=True)
    stage = parser.parse_args().staging.resolve()
    with tempfile.TemporaryDirectory() as directory:
        work = Path(directory)
        (work / "Base.def").write_text(
            "DEFINITION MODULE Base;\n" + "\n" * 22 + "VAR external: INTEGER;\nEND Base.\n"
        )
        (work / "Consumer.mod").write_text(
            "MODULE Consumer;\n"
            "FROM Base IMPORT external;\n"
            "VAR local: INTEGER;\n"
            "BEGIN\n"
            "END Consumer.\n"
        )
        result = subprocess.run(
            [stage / "bin/ack", "-mem22", "-c.k", "-I.", "Consumer.mod", "-o", "Consumer.k"],
            cwd=work, env=dict(os.environ, ACKDIR=str(stage)), capture_output=True,
            text=True, check=True, timeout=30,
        )
        diagnostics = result.stderr.splitlines()
        expected = {
            '"Consumer.mod", line 3: (warning) variable "local" never used/assigned',
            '"Consumer.mod", line 5: (warning) variable "external" imported but not used/assigned',
        }
        if len(diagnostics) != len(expected) or set(diagnostics) != expected:
            raise RuntimeError(f"Unexpected warning locations:\n{result.stderr}")
    print("Modula-2 local and imported variable warning locations passed")


if __name__ == "__main__":
    main()
