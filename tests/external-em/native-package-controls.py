#!/usr/bin/env python3
"""Exercise native runner packaging refusals against variants of a real Linux SDK."""

import argparse
import copy
import hashlib
import io
import json
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile


PACKAGER = Path(__file__).resolve().parents[2] / "scripts/package-native-em-runner.py"
ENTRY = "ack/lib/ack/em_int"
NOTICE = "ack/share/doc/ack/Copyright"
POINTER = "ack/share/doc/ack/SOURCE.txt"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sdk", type=Path, required=True)
    sdk = parser.parse_args().sdk
    identity = json.loads(sdk.with_name(sdk.name[:-7] + ".manifest.json").read_bytes())
    # Retain the actual SDK executable and provenance. Other compiler files
    # cannot affect the standalone runner and need not be recompressed per case.
    members = {}
    with tarfile.open(sdk, "r:gz") as archive:
        for name in [ENTRY, NOTICE, POINTER, "ack/SOURCE.json"]:
            member = archive.getmember(name)
            members[name] = (member, archive.extractfile(member).read())

    with tempfile.TemporaryDirectory() as directory:
        work = Path(directory)

        def check(label, expected, *, remove=None, replace=None, extra=(), sidecar=None, corrupt=False):
            case = work / label
            case.mkdir()
            fixture = case / sdk.name
            entries = members.copy()
            if remove:
                del entries[remove]
            entries.update(replace or {})
            with tarfile.open(fixture, "w:gz") as archive:
                for member, contents in [*entries.values(), *extra]:
                    info = copy.copy(member)
                    info.size = len(contents)
                    archive.addfile(info, io.BytesIO(contents))
            data = fixture.read_bytes()
            manifest = dict(identity, artifact={"filename": sdk.name, "bytes": len(data),
                                                 "sha256": hashlib.sha256(data).hexdigest()})
            manifest.update(sidecar or {})
            fixture.with_name(fixture.name[:-7] + ".manifest.json").write_text(json.dumps(manifest))
            if corrupt:
                with fixture.open("ab") as stream:
                    stream.write(b"changed after checksum")
            destination = case / "output"
            result = subprocess.run([sys.executable, PACKAGER, "--sdk", fixture, "--output", destination],
                                    capture_output=True, text=True, timeout=30)
            if expected is None:
                passed = result.returncode == 0 and len(list(destination.glob("*.tar.gz"))) == 1
            else:
                passed = (result.returncode != 0 and expected in result.stderr
                          and not list(destination.glob("*")))
            if not passed:
                raise SystemExit(f"{label}: unexpected status {result.returncode}: {result.stderr}")
            print("PASS", label)

        check("unaltered runner and provenance", None)
        check("tampered SDK", "SHA-256", corrupt=True)
        check("different inner source identity", "identities disagree", sidecar={"sourceTree": "0" * 40})
        check("missing license", "missing", remove=NOTICE)
        check("stale source pointer", "source pointer", replace={POINTER: (members[POINTER][0], b"stale")})
        check("duplicate executable", "duplicate", extra=[members[ENTRY]])
        link = tarfile.TarInfo(ENTRY)
        link.type = tarfile.SYMTYPE
        link.linkname = "../elsewhere"
        check("symlink executable", "non-regular", replace={ENTRY: (link, b"")})
        entry_info, executable = members[ENTRY]
        no_execute = copy.copy(entry_info)
        no_execute.mode = 0o644
        check("missing execute mode", "execute permission", replace={ENTRY: (no_execute, executable)})
        check("substituted host ELF", "interpreter failed",
              replace={ENTRY: (entry_info, Path("/bin/true").read_bytes())})


if __name__ == "__main__":
    main()
