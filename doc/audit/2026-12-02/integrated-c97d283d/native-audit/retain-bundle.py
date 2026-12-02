#!/usr/bin/env python3
"""Retain an output directory in a deterministic, independently replayed bundle."""
import argparse
import gzip
import hashlib
import io
import json
from pathlib import Path
import tarfile


def sha(data):
    return hashlib.sha256(data).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path, help="destination .tar.gz")
    args = parser.parse_args()
    rows = []
    for path in sorted(args.directory.rglob("*")):
        if path.is_dir():
            continue
        if path.is_symlink() or not path.is_file():
            raise RuntimeError("unsupported retained output: " + str(path))
        data = path.read_bytes()
        rows.append({"path": path.relative_to(args.directory).as_posix(), "bytes": len(data), "sha256": sha(data)})
    with args.output.open("wb") as raw:
        with gzip.GzipFile(fileobj=raw, filename="", mode="wb", mtime=0) as compressed:
            with tarfile.open(fileobj=compressed, mode="w") as archive:
                for row in rows:
                    data = (args.directory / row["path"]).read_bytes()
                    info = tarfile.TarInfo(row["path"])
                    info.size = len(data)
                    info.mode = 0o644
                    info.mtime = 0
                    archive.addfile(info, io.BytesIO(data))
    with tarfile.open(args.output, "r:gz") as archive:
        members = archive.getmembers()
        if [member.name for member in members] != [row["path"] for row in rows]:
            raise RuntimeError("retained membership differs")
        for member, row in zip(members, rows):
            data = archive.extractfile(member).read()
            if data != (args.directory / row["path"]).read_bytes() or len(data) != row["bytes"] or sha(data) != row["sha256"]:
                raise RuntimeError("retained bytes differ")
    result = {"status": "passed", "bundle": args.output.name, "bytes": args.output.stat().st_size,
              "sha256": sha(args.output.read_bytes()), "files": rows,
              "fileCount": len(rows), "expandedBytes": sum(row["bytes"] for row in rows),
              "inventorySha256": sha(json.dumps(rows, sort_keys=True, separators=(",", ":")).encode())}
    args.output.with_name(args.output.name.removesuffix(".tar.gz") + "-inventory.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({key: value for key, value in result.items() if key != "files"}))


if __name__ == "__main__":
    main()
