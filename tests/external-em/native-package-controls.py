#!/usr/bin/env python3
"""Exercise native runner packaging refusals against variants of a real native SDK."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import copy
import hashlib
import io
import json
from pathlib import Path
import struct
import subprocess
import sys
import tarfile
import tempfile


PACKAGER = Path(__file__).resolve().parents[2] / "scripts/package-native-em-runner.py"
ENTRY = "ack/lib/ack/em_int"
NOTICE = "ack/share/doc/ack/Copyright"
POINTER = "ack/share/doc/ack/SOURCE.txt"


def pack(fixture, destination):
    return subprocess.run([sys.executable, PACKAGER, "--sdk", fixture, "--output", destination],
                          capture_output=True, text=True, timeout=30)


def products(destination):
    return {p.name: p.read_bytes() for p in destination.iterdir()} if destination.exists() else {}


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

        def check(label, expected, *, remove=None, replace=None, extra=(), sidecar=None, corrupt=False, output=None):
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
            destination = output or case / "output"
            before = products(destination)
            result = pack(fixture, destination)
            if expected is None:
                passed = result.returncode == 0 and len(list(destination.glob("*.tar.gz"))) == 1
            else:
                passed = (result.returncode != 0 and expected in result.stderr
                          and products(destination) == before)
            if not passed:
                raise SystemExit(f"{label}: unexpected status {result.returncode}: {result.stderr}")
            print("PASS", label)
            return fixture, destination

        original, published = check("unaltered runner and provenance", None)
        complete = products(published)
        next(published.glob("*.manifest.json")).unlink()
        retry = pack(original, published)
        if retry.returncode or products(published) != complete:
            raise SystemExit("exact retry failed to restore the matching sidecar: " + retry.stderr)
        print("PASS recovered a missing sidecar")
        # A second SDK with the same version can contain different bytes while
        # still carrying the same valid interpreter, notices and source record.
        unrelated = tarfile.TarInfo("ack/share/example.txt")
        other, _ = check("same version, different SDK", "conflicting existing", output=published,
                         extra=[(unrelated, b"additional SDK content")])
        concurrent = work / "concurrent"
        candidates = (original, other)
        with ThreadPoolExecutor(max_workers=2) as workers:
            attempts = [workers.submit(pack, candidate, concurrent) for candidate in candidates]
            outcomes = [attempt.result().returncode for attempt in attempts]
        if sorted(outcomes) != [0, 1] or pack(candidates[outcomes.index(0)], concurrent).returncode:
            raise SystemExit("concurrent writers failed to publish one complete matching bundle")
        print("PASS concurrent suppliers")
        orphan = work / "orphan"
        orphan.mkdir()
        (orphan / next(published.glob("*.sha256")).name).write_bytes(b"conflicting checksum")
        before = products(orphan)
        refusal = pack(original, orphan)
        if not refusal.returncode or "conflicting existing" not in refusal.stderr or products(orphan) != before:
            raise SystemExit("orphaned checksum conflict changed the destination")
        print("PASS orphaned checksum conflict")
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
        arm = identity["host"] == "darwin-arm64"
        other_host = "linux-x86_64" if arm else "darwin-arm64"
        check("foreign SDK", "matching native SDK", sidecar={"host": other_host})
        wrong_cpu = bytearray(executable)
        if arm:
            struct.pack_into("<I", wrong_cpu, 4, 0x01000007)  # CPU_TYPE_X86_64
        else:
            struct.pack_into("<H", wrong_cpu, 18, 183)  # EM_AARCH64
        check("foreign interpreter", "Mach-O" if arm else "ELF",
              replace={ENTRY: (entry_info, wrong_cpu)})
        # macOS system utilities may be universal binaries. Use the SDK's own
        # thin native driver there so the execution probe must reject it.
        with tarfile.open(sdk, "r:gz") as archive:
            substitute = archive.extractfile("ack/bin/ack").read() if arm else Path("/bin/true").read_bytes()
        check("substituted host executable", "interpreter failed",
              replace={ENTRY: (entry_info, substitute)})


if __name__ == "__main__":
    main()
