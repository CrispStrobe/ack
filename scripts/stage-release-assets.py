#!/usr/bin/env python3
"""Collect verified release assets into one directory with a SHA256SUMS.

Used by .github/workflows/release.yml, both to publish a new release and to
add assets to an existing one.  Every compiler package must come with its
manifest and .sha256 file, name the expected source revision and version,
and match its checksums; the Wasm bundle must match its own SHA256SUMS and
manifest revision.  A host that is required but absent is an error; an
optional one that is absent is listed in missing.md for the release notes.

With --existing-sums, the SHA256SUMS of an existing release is merged: lines
for files staged now are replaced, all other lines are kept.
"""

import argparse
import hashlib
import json
from pathlib import Path
import shutil
import sys

OPTIONAL_LABELS = {
    "darwin-x86_64": "macOS x86_64 compiler archive",
    "darwin-arm64": "macOS arm64 compiler archive",
    "wasm": "WebAssembly compiler bundle",
}


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def check_sums(sums_file):
    """Verify a sha256sum-format file against the files next to it."""
    for line in sums_file.read_text().splitlines():
        if not line.strip():
            continue
        digest, name = line.split(None, 1)
        name = name.lstrip("*")
        target = sums_file.parent / name
        if not target.is_file() or sha256(target) != digest:
            raise SystemExit("checksum mismatch: %s (from %s)" % (target, sums_file.name))


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--packages", type=Path, required=True,
                        help="directory holding the downloaded ack-release-* artifacts")
    parser.add_argument("--wasm", type=Path, help="directory holding the brickwright-ack-wasm artifact")
    parser.add_argument("--version", required=True)
    parser.add_argument("--revision", required=True)
    parser.add_argument("--require", action="append", default=[],
                        help="host that must be present (repeatable)")
    parser.add_argument("--optional", action="append", default=[],
                        help="host (or 'wasm') that was requested but may be absent")
    parser.add_argument("--existing-sums", type=Path, help="SHA256SUMS of the existing release")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    out = args.output
    out.mkdir(parents=True, exist_ok=True)
    staged = []
    hosts = set()

    for manifest_path in sorted(args.packages.glob("*.manifest.json")) if args.packages.is_dir() else []:
        manifest = json.loads(manifest_path.read_text())
        host = manifest["host"]
        stem = manifest_path.name[: -len(".manifest.json")]
        check_sums(manifest_path.parent / (stem + ".sha256"))
        if manifest["revision"] != args.revision or manifest["version"] != args.version:
            raise SystemExit("%s names %s at %s, expected %s at %s" % (
                manifest_path.name, manifest["version"], manifest["revision"],
                args.version, args.revision))
        artifact = manifest_path.parent / manifest["artifact"]["filename"]
        if sha256(artifact) != manifest["artifact"]["sha256"]:
            raise SystemExit("manifest checksum mismatch: " + artifact.name)
        for path in (artifact, manifest_path, manifest_path.parent / (stem + ".sha256")):
            shutil.copyfile(path, out / path.name)
            staged.append(path.name)
        hosts.add(host)

    if args.wasm and (args.wasm / "SHA256SUMS").is_file():
        check_sums(args.wasm / "SHA256SUMS")
        check_sums(args.wasm / "external-em-SHA256SUMS")
        for name in ("manifest.json", "external-em-manifest.json"):
            revision = json.loads((args.wasm / name).read_text())["source"]["revision"]
            if revision != args.revision:
                raise SystemExit("Wasm %s names revision %s, expected %s" % (name, revision, args.revision))
        prefix = "ack-" + args.version + "-"
        for source, target in (("ack-wasm.zip", "wasm.zip"),
                               ("manifest.json", "wasm.manifest.json"),
                               ("build-receipt.json", "wasm.build-receipt.json"),
                               ("ack-external-em-wasm.zip", "external-em-wasm.zip"),
                               ("external-em-manifest.json", "external-em-wasm.manifest.json")):
            shutil.copyfile(args.wasm / source, out / (prefix + target))
            staged.append(prefix + target)
        hosts.add("wasm")

    absent = [host for host in args.require if host not in hosts]
    if absent:
        raise SystemExit("required release assets are missing: " + ", ".join(absent))
    missing = [host for host in args.optional if host not in hosts]

    sums = {}
    if args.existing_sums and args.existing_sums.is_file():
        for line in args.existing_sums.read_text().splitlines():
            if line.strip():
                digest, name = line.split(None, 1)
                sums[name.lstrip("*")] = digest
    for name in staged:
        sums[name] = sha256(out / name)
    (out / "SHA256SUMS").write_text("".join("%s  %s\n" % (sums[name], name) for name in sorted(sums)))

    note = ""
    if missing:
        note = ("**Not in this release yet:** " +
                ", ".join(OPTIONAL_LABELS.get(host, host) for host in missing) +
                ". Their builds did not finish; they may be added to this release later.\n")
    (args.output.parent / "missing.md").write_text(note)

    print("staged: " + ", ".join(sorted(staged)))
    print("missing: " + (", ".join(missing) or "none"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
