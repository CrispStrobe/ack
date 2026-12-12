#!/usr/bin/env python3
"""Verify a native ACK compiler distribution without installing or executing it.

Checks byte identity and an explicitly selected source/host, not authenticity.
Obtain the expected revision and checksums from a trusted release channel.
"""

import argparse
import hashlib
import json
from pathlib import Path
import re
import tarfile


ARCHIVE_HOSTS = {"linux-x86_64", "darwin-x86_64", "darwin-arm64"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(path):
    value = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            value.update(chunk)
    return value.hexdigest()


def verify(manifest_path, revision, host):
    require(re.fullmatch(r"[0-9a-f]{40}", revision), "expected full Git revision")
    require(host in ARCHIVE_HOSTS or host == "windows-x86_64", "unsupported native package host")
    manifest = json.loads(manifest_path.read_bytes())
    require(isinstance(manifest, dict), "invalid manifest")
    require(type(manifest.get("schemaVersion")) is int and manifest["schemaVersion"] == 1,
            "unsupported manifest schema")
    require(manifest.get("revision") == revision, "revision mismatch")
    require(manifest.get("host") == host, "host mismatch")
    tree = manifest.get("sourceTree")
    require(isinstance(tree, str) and re.fullmatch(r"[0-9a-f]{40}", tree),
            "invalid source tree")
    version = manifest.get("version")
    require(isinstance(version, str) and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", version),
            "invalid version")
    stem = "ack-" + version + "-" + host
    require(manifest_path.name == stem + ".manifest.json", "manifest filename mismatch")
    name = stem + (".tar.gz" if host in ARCHIVE_HOSTS else "-setup.exe")
    artifact = manifest.get("artifact")
    require(isinstance(artifact, dict) and artifact.get("filename") == name,
            "artifact filename mismatch")
    size = artifact.get("bytes")
    sha = artifact.get("sha256")
    require(type(size) is int and size > 0, "invalid artifact size")
    require(isinstance(sha, str) and re.fullmatch(r"[0-9a-f]{64}", sha),
            "invalid artifact digest")
    payload = manifest_path.with_name(name)
    checksum_path = manifest_path.with_name(stem + ".sha256")
    expected = {name: sha, manifest_path.name: digest(manifest_path)}
    actual = {}
    for line in checksum_path.read_text(encoding="ascii").splitlines():
        match = re.fullmatch(r"([0-9a-f]{64})  ([A-Za-z0-9._-]+)", line)
        require(match is not None, "malformed checksum entry")
        checksum, filename = match.groups()
        require(filename not in actual, "duplicate checksum entry")
        actual[filename] = checksum
    require(actual == expected, "checksum inventory mismatch")
    require(payload.stat().st_size == size and digest(payload) == sha,
            "artifact bytes mismatch")
    if host in ARCHIVE_HOSTS:
        # Read the source record without extracting any archive member.
        with tarfile.open(payload, "r:gz") as archive:
            members = [member for member in archive
                       if member.name == "ack/SOURCE.json"]
            require(len(members) == 1 and members[0].isfile()
                    and 0 < members[0].size <= 65536, "invalid embedded source record")
            with archive.extractfile(members[0]) as stream:
                embedded = json.load(stream)
            require(embedded == {key: value for key, value in manifest.items()
                                 if key != "artifact"}, "embedded source record mismatch")
    return {"revision": revision, "host": host, "artifact": name, "bytes": size,
            "sha256": sha, "scope": "identity-only; no signature or execution check"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--revision", required=True, help="expected full Git commit")
    parser.add_argument("--host", required=True)
    args = parser.parse_args()
    try:
        result = verify(args.manifest, args.revision, args.host)
    except (OSError, ValueError, tarfile.TarError, EOFError) as error:
        parser.exit(1, "verification failed: " + str(error) + "\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
