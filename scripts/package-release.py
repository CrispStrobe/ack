#!/usr/bin/env python3
"""Package a built ACK compiler with source identity and SHA-256 checksums.

This records the bytes actually built; it does not assert that different hosts
will produce byte-identical compilers or qualify every installed target.
"""

import argparse
import gzip
import hashlib
import io
import json
from pathlib import Path
import re
import shutil
import subprocess
import tarfile

import linux_runtime


ROOT = Path(__file__).resolve().parents[1]


def git(*args):
    return subprocess.check_output(["git", "-C", str(ROOT), *args], text=True).strip()


def sha256(path):
    result = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            result.update(block)
    return result.hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--staging", type=Path, help="built compiler installation")
    source.add_argument("--installer", type=Path, help="built Windows installer")
    parser.add_argument("--host", required=True, help="host label, e.g. linux-x86_64")
    parser.add_argument("--linux-release-baseline", action="store_true",
                        help="require the qualified Linux release glibc and libconfig baseline")
    parser.add_argument("--version", help="release tag; defaults to the full commit ID")
    parser.add_argument("--output", type=Path, default=ROOT / ".obj" / "release")
    args = parser.parse_args()
    if args.linux_release_baseline and (args.host != linux_runtime.HOST or not args.staging):
        parser.error("--linux-release-baseline requires --staging and --host linux-x86_64")
    revision = git("rev-parse", "HEAD")
    version = args.version or revision
    for label in (args.host, version):
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", label):
            parser.error("host and version must be safe filename components")
    # .gitignore excludes the native build tree. The Windows installer is the
    # remaining known build product; all other untracked files may affect inputs.
    changed = git("status", "--porcelain", "--untracked-files=all", "--", ".",
                  ":(top,exclude)ack-setup.exe")
    if changed:
        parser.error("source tree changed; commit or restore sources before packaging:\n" + changed)
    args.output.mkdir(parents=True, exist_ok=True)
    stem = "ack-" + version + "-" + args.host
    epoch = int(git("show", "-s", "--format=%ct", "HEAD"))
    manifest = {
        "schemaVersion": 1,
        "repository": "https://github.com/CrispStrobe/ack",
        "revision": revision,
        "sourceTree": git("show", "-s", "--format=%T", "HEAD"),
        "sourceCommitTime": git("show", "-s", "--format=%cI", "HEAD"),
        "host": args.host,
        "version": version,
        "sourceUrl": "https://github.com/CrispStrobe/ack/tree/" + revision,
        "qualification": "See the workflows for this exact revision; installed targets are not all execution-qualified.",
    }
    if args.staging:
        staging = args.staging.resolve()
        if not (staging / "bin" / "ack").is_file():
            parser.error("staging directory does not contain bin/ack")
        if args.host == linux_runtime.HOST:
            try:
                manifest["linuxRuntime"] = linux_runtime.inventory(staging)
                if args.linux_release_baseline:
                    linux_runtime.check_release_baseline(manifest["linuxRuntime"])
            except (ValueError, OSError, subprocess.SubprocessError) as error:
                parser.error(f"cannot inspect Linux host tools: {error}")
        output = args.output / (stem + ".tar.gz")
        # Keep the archive stable for a fixed staged tree and preserve executable
        # modes, which a raw upload-artifact directory would otherwise discard.
        def normalize(info):
            info.uid = info.gid = 0
            info.uname = info.gname = "root"
            info.mtime = epoch
            return info
        generated = {"ack/SOURCE.json", "ack/share/doc/ack/Copyright",
                     "ack/share/doc/ack/SOURCE.txt"}
        if "linuxRuntime" in manifest:
            generated.add("ack/" + linux_runtime.CHECKER)
        def staged_member(info):
            return None if info.name in generated else normalize(info)
        with output.open("wb") as raw:
            with gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=epoch) as gz:
                with tarfile.open(fileobj=gz, mode="w") as archive:
                    archive.add(staging, arcname="ack", filter=staged_member)
                    if "linuxRuntime" in manifest:
                        checker = Path(linux_runtime.__file__).read_bytes()
                        info = normalize(tarfile.TarInfo("ack/" + linux_runtime.CHECKER))
                        info.size = len(checker)
                        info.mode = 0o755
                        archive.addfile(info, io.BytesIO(checker))
                    provenance = (json.dumps(manifest, indent=2) + "\n").encode()
                    info = normalize(tarfile.TarInfo("ack/SOURCE.json"))
                    info.size = len(provenance)
                    info.mode = 0o644
                    archive.addfile(info, io.BytesIO(provenance))
                    # Preserve the upstream license and a durable exact-source
                    # pointer in the extracted installation itself.
                    notices = {
                        "Copyright": (ROOT / "Copyright").read_bytes(),
                        "SOURCE.txt": (
                            "Amsterdam Compiler Kit - CrispStrobe fork\n"
                            "Source and full historical notices: " + manifest["sourceUrl"] + "\n"
                            "Git revision: " + revision + "\n"
                            "Git tree: " + manifest["sourceTree"] + "\n"
                            "See SOURCE.json for package source identity and workflow qualification.\n"
                        ).encode(),
                    }
                    for name, contents in notices.items():
                        info = normalize(tarfile.TarInfo("ack/share/doc/ack/" + name))
                        info.size = len(contents)
                        info.mode = 0o644
                        archive.addfile(info, io.BytesIO(contents))
    else:
        if not args.installer.is_file():
            parser.error("installer does not exist")
        output = args.output / (stem + "-setup.exe")
        shutil.copyfile(args.installer, output)
    changed = git("status", "--porcelain", "--untracked-files=all", "--", ".",
                  ":(top,exclude)ack-setup.exe")
    if (git("rev-parse", "HEAD") != revision or
            git("show", "-s", "--format=%T", "HEAD") != manifest["sourceTree"] or
            changed):
        parser.error("source identity changed while packaging; no verified manifest written:\n" + changed)
    manifest["artifact"] = {"filename": output.name, "bytes": output.stat().st_size,
                            "sha256": sha256(output)}
    manifest_path = args.output / (stem + ".manifest.json")
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n")
    checksum_path = args.output / (stem + ".sha256")
    checksum_path.write_text("".join(sha256(path) + "  " + path.name + "\n"
                                     for path in (output, manifest_path)))
    print(output)
    print(manifest_path)
    print(checksum_path)


if __name__ == "__main__":
    main()
