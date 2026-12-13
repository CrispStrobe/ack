#!/usr/bin/env python3
"""Collect verified release assets into one directory with a SHA256SUMS.

Used by .github/workflows/release.yml, both to publish a new release and to
add assets to an existing one.  Every compiler package must come with its
manifest and .sha256 file, name the expected source revision and version,
and match its checksums; the Wasm bundle must match its own SHA256SUMS and
manifest revision.  A host that is required but absent is an error; an
optional one that is absent is listed in missing.md for the release notes.

Use --target-matrix for a new release or rehearsal. With --existing-sums,
replace only entries for files staged now and keep the rest of the inventory.
"""

import argparse
import json
from pathlib import Path
import re
import runpy
import shutil
import sys
import tarfile
from urllib.parse import quote, unquote, urlsplit, urlunsplit

native = runpy.run_path(str(Path(__file__).with_name("verify-native-package.py")))
sha256 = native["digest"]
ROOT = Path(__file__).resolve().parents[1]

OPTIONAL_LABELS = {
    "darwin-x86_64": "macOS x86_64 compiler archive",
    "darwin-arm64": "macOS arm64 compiler archive",
    "wasm": "WebAssembly compiler bundle",
}


def read_sums(sums_file):
    sums = {}
    for line in sums_file.read_text(encoding="ascii").splitlines():
        match = re.fullmatch(r"([0-9a-f]{64}) [ *]([A-Za-z0-9][A-Za-z0-9._-]*)", line)
        if not match or match[2] == "SHA256SUMS" or match[2] in sums:
            raise SystemExit(f"invalid or duplicate entry in {sums_file}: {line!r}")
        sums[match[2]] = match[1]
    if not sums:
        raise SystemExit(f"empty checksum inventory: {sums_file}")
    return sums


def check_sums(sums_file, required):
    """Verify every recorded file and require coverage of the published subset."""
    sums = read_sums(sums_file)
    missing = required - sums.keys()
    if missing:
        raise SystemExit(f"{sums_file} omits " + ", ".join(sorted(missing)))
    for name, digest in sums.items():
        target = sums_file.parent / name
        if not target.is_file() or sha256(target) != digest:
            raise SystemExit("checksum mismatch: %s (from %s)" % (target, sums_file.name))


def release_notes(version, revision):
    """Render the checked-out draft with immutable links for publication."""
    header = (ROOT / "util/ack/version.h").read_text(encoding="utf-8")
    versions = re.findall(r'^#define ACK_VERSION "([0-9]+\.[0-9]+\.[0-9]+(?:-[a-z]+\.[0-9]+)?)"$',
                          header, re.MULTILINE)
    if len(versions) != 1:
        raise ValueError("expected one ACK_VERSION in util/ack/version.h")
    built = versions[0]
    if not re.fullmatch(r"[0-9a-f]{40}", revision) or version not in ("v" + built, revision):
        raise ValueError("release notes version or revision does not match the source")
    path = ROOT / "doc" / ("RELEASE-NOTES-" + built + ".md")
    draft = path.read_text(encoding="utf-8")
    heading, _, body = draft.partition("\n")
    if heading != "# ACK " + built + " — draft release notes" or not body.strip():
        raise ValueError("expected nonempty draft release notes for ACK " + built)

    def link(match):
        url = urlsplit(match[1])
        if url.scheme or url.netloc or not url.path:
            return match[0]
        target = (path.parent / unquote(url.path)).resolve()
        try:
            relative = target.relative_to(ROOT.resolve())
        except ValueError:
            raise ValueError("release notes link leaves the source tree")
        if not target.is_file():
            raise ValueError("release notes link is missing: " + relative.as_posix())
        absolute = urlunsplit(("https", "github.com",
                              "/CrispStrobe/ack/blob/" + revision + "/" +
                              quote(relative.as_posix()), url.query, url.fragment))
        return "](" + absolute + ")"

    body = re.sub(r"\]\(([^\s()]+)\)", link, body)
    return "# ACK " + built + "\n" + body.rstrip() + "\n"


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
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--existing-sums", type=Path, help="SHA256SUMS of the existing release")
    mode.add_argument("--target-matrix", type=Path, help="Linux target-matrix.txt for this build")
    parser.add_argument("--release-notes", action="store_true",
                        help="include the source release notes in a new release or rehearsal")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    if args.release_notes and not args.target_matrix:
        parser.error("--release-notes requires --target-matrix")
    notes = release_notes(args.version, args.revision) if args.release_notes else None
    sums = read_sums(args.existing_sums) if args.existing_sums else {}
    out = args.output
    if out.exists() and any(out.iterdir()):
        raise SystemExit("release output must be empty: " + str(out))
    out.mkdir(parents=True, exist_ok=True)
    staged = []
    hosts = set()
    if args.target_matrix:
        if not args.target_matrix.read_bytes().strip():
            raise SystemExit("empty target matrix")
        shutil.copyfile(args.target_matrix, out / "target-matrix.txt")
        staged.append("target-matrix.txt")

    for manifest_path in sorted(args.packages.glob("*.manifest.json")) if args.packages.is_dir() else []:
        manifest = json.loads(manifest_path.read_text())
        host = manifest["host"]
        stem = manifest_path.name[: -len(".manifest.json")]
        native["verify"](manifest_path, args.revision, host)
        if manifest["revision"] != args.revision or manifest["version"] != args.version:
            raise SystemExit("%s names %s at %s, expected %s at %s" % (
                manifest_path.name, manifest["version"], manifest["revision"],
                args.version, args.revision))
        artifact = manifest_path.parent / manifest["artifact"]["filename"]
        for path in (artifact, manifest_path, manifest_path.parent / (stem + ".sha256")):
            shutil.copyfile(path, out / path.name)
            staged.append(path.name)
        hosts.add(host)

    if args.wasm and args.wasm.is_dir() and any(args.wasm.iterdir()):
        check_sums(args.wasm / "SHA256SUMS", {"ack-wasm.zip", "manifest.json", "build-receipt.json"})
        check_sums(args.wasm / "external-em-SHA256SUMS",
                   {"ack-external-em-wasm.zip", "external-em-manifest.json"})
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

    note = ""
    if missing:
        note = ("This staged build omits " +
                ", ".join(OPTIONAL_LABELS.get(host, host) for host in missing) +
                ". Their builds did not finish. They may be added to this release later.\n")
    (args.output.parent / "missing.md").write_text(note)

    if notes is not None:
        (out / "RELEASE-NOTES.md").write_text(notes + ("\n" + note if note else ""),
                                             encoding="utf-8")
        staged.append("RELEASE-NOTES.md")
    for name in staged:
        sums[name] = sha256(out / name)
    (out / "SHA256SUMS").write_text("".join("%s  %s\n" % (sums[name], name) for name in sorted(sums)))

    print("staged: " + ", ".join(sorted(staged)))
    print("missing: " + (", ".join(missing) or "none"))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, KeyError, tarfile.TarError, EOFError) as error:
        sys.exit("release staging failed: " + str(error))
