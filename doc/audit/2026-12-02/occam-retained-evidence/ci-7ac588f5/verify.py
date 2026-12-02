#!/usr/bin/env python3
"""Verify archived CI Occam bytes and replay with the exact reviewed harness.

No compiler or target runtime is executed. --corruptions additionally repeats
the retained-evidence mutation tests against temporary copies of each bundle.
"""

import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path, PurePosixPath
import subprocess
import sys
import tarfile
import tempfile

sys.dont_write_bytecode = True
REVISION = "7ac588f5814e4cac69e4f50d4bfde15737fc70ab"
TARGETS = ("em22", "em24", "em44", "emvm", "linux386", "linux68k", "linuxmips", "linuxppc")


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", type=Path, required=True)
    parser.add_argument("--corruptions", action="store_true")
    args = parser.parse_args()
    base = Path(__file__).resolve().parent
    source = args.source_root.resolve()
    revision = subprocess.check_output(["git", "-C", str(source), "rev-parse", "HEAD"], text=True).strip()
    dirty = subprocess.check_output(["git", "-C", str(source), "status", "--porcelain"], text=True).strip()
    require(revision == REVISION and not dirty, "source checkout must be clean at the exact reviewed revision")
    provenance = json.loads((base / "source-and-tool-provenance.json").read_text())
    for path, digest in provenance["harnessHashes"].items():
        require(sha256((source / path).read_bytes()) == digest, f"harness hash differs: {path}")
    spec = importlib.util.spec_from_file_location("occam_evidence", source / "scripts/occam_runtime_evidence.py")
    gate = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(gate)
    manifest = json.loads((base / "bundles.json").read_text())
    require(set(manifest["targets"]) == set(TARGETS), "wrong target membership")
    counts = {}
    # Keep temporary replay data under this audit directory; remove it on exit.
    with tempfile.TemporaryDirectory(prefix="verify-", dir=base) as temporary:
        temporary = Path(temporary)
        for target in TARGETS:
            record = manifest["targets"][target]
            archive = base / record["archive"]
            raw = archive.read_bytes()
            require(len(raw) == record["bytes"] and sha256(raw) == record["sha256"], f"archive differs: {target}")
            expected = record["files"]
            with tarfile.open(archive, "r:xz") as tar:
                members = tar.getmembers()
                require(len(members) == len(expected), f"archive count differs: {target}")
                require({member.name for member in members} == set(expected), f"archive membership differs: {target}")
                for member in members:
                    path = PurePosixPath(member.name)
                    require(member.isfile() and not path.is_absolute() and ".." not in path.parts
                            and path.parts[0] == target, f"unsafe archive member: {member.name}")
                    data = tar.extractfile(member).read()
                    identity = expected[member.name]
                    require(len(data) == identity["bytes"] and sha256(data) == identity["sha256"],
                            f"member differs: {member.name}")
                    output = temporary.joinpath(*path.parts)
                    output.parent.mkdir(parents=True, exist_ok=True)
                    output.write_bytes(data)
            output = temporary / target
            receipt = json.loads((output / "qualification.json").read_text())
            require(receipt["revision"] == REVISION and receipt["worktree_dirty"] is False, f"source identity differs: {target}")
            counts[target] = gate.verify_receipt(output, source_root=source)
            if args.corruptions:
                env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", TMPDIR=str(temporary))
                result = subprocess.run([sys.executable, str(source / "tests/occam/retained-evidence.py"),
                                         "--output", str(output)], env=env, capture_output=True, text=True)
                require(result.returncode == 0 and "Ran 13 tests" in result.stderr and result.stderr.rstrip().endswith("OK"),
                        f"corruption controls failed: {target}\n{result.stderr}")
                counts[target]["corruption_groups"] = 13
    print(json.dumps({"status": "passed", "source": REVISION, "targets": counts}, indent=2))


if __name__ == "__main__":
    main()
