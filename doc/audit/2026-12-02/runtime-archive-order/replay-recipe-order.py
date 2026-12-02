#!/usr/bin/env python3
"""Replay the archive-order regression against exact, isolated Git inputs.

This compares source discovery, not compiled archives or application execution.
Only read-only Git commands are used; the mutable checkout supplies no recipe
or globbed source input. Outputs are a JSON receipt and the two captured logs.
"""

import argparse
import ast
from datetime import datetime, timezone
import fnmatch
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile


BEFORE = "21d71c8f6e3efe2e33ec997646c0b92cebebe0fa"
AFTER = "7dffb7982ff64109c60263814eb150064f5acef4"
TEST = "tests/wasm/runtime-archive-order.py"
HELPER = "build/archive.py"


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def git(repository, *args):
    return subprocess.check_output(["git", "-C", str(repository), *args])


def tree(repository, revision):
    entries = {}
    for row in git(repository, "ls-tree", "-r", "-z", revision).split(b"\0"):
        if not row:
            continue
        metadata, raw_path = row.split(b"\t", 1)
        mode, kind, oid = metadata.decode("ascii").split()
        entries[raw_path.decode("utf-8")] = {
            "mode": mode, "type": kind, "gitBlob": oid,
        }
    return entries


def load_blobs(repository, oids):
    ordered = sorted(set(oids))
    command = ["git", "-C", str(repository), "cat-file", "--batch"]
    result = subprocess.run(command, input=("\n".join(ordered) + "\n").encode(),
                            capture_output=True, check=True)
    data = result.stdout
    offset = 0
    blobs = {}
    for expected in ordered:
        end = data.index(b"\n", offset)
        oid, kind, length = data[offset:end].decode("ascii").split()
        require(oid == expected and kind == "blob", "unexpected Git object")
        start = end + 1
        content = data[start:start + int(length)]
        require(len(content) == int(length), "truncated Git blob")
        require(data[start + int(length):start + int(length) + 1] == b"\n",
                "invalid Git batch separator")
        actual = hashlib.sha1(b"blob " + str(len(content)).encode() + b"\0" + content).hexdigest()
        require(actual == oid, "Git blob content identity mismatch")
        blobs[oid] = content
        offset = start + int(length) + 1
    require(offset == len(data), "unexpected trailing Git batch data")
    return blobs


def recipe_paths(entries):
    return sorted(path for path in entries
                  if re.fullmatch(r"(?:plat/[^/]+/libsys|mach/[^/]+/libem)/build\.py", path))


def glob_patterns(content, path):
    result = []
    for node in ast.walk(ast.parse(content, filename=path)):
        if not isinstance(node, ast.Call) or not isinstance(node.func, ast.Name):
            continue
        if node.func.id not in {"glob", "sorted_glob"}:
            continue
        require(node.args and isinstance(node.args[0], ast.Constant)
                and isinstance(node.args[0].value, str), "nonliteral glob: " + path)
        pattern = node.args[0].value
        require("**" not in pattern and pattern.count("*") == 1
                and "*" in pattern.rsplit("/", 1)[-1]
                and "?" not in pattern and "[" not in pattern,
                "review changed glob semantics: " + pattern)
        result.append(pattern)
    return sorted(set(result))


def matched_sources(entries, patterns):
    result = set()
    for pattern in patterns:
        directory, leaf = pattern.rsplit("/", 1)
        matches = [path for path in entries
                   if path.rsplit("/", 1)[0] == directory
                   and fnmatch.fnmatchcase(path.rsplit("/", 1)[1], leaf)]
        result.update(matches)
    return sorted(result)


def identity(entry, content):
    return {"mode": entry["mode"], "gitBlob": entry["gitBlob"],
            "bytes": len(content), "sha256": digest(content)}


def run_case(repository, revision, entries, recipes, source_paths, blobs,
             test_bytes, helper_bytes, output, label):
    with tempfile.TemporaryDirectory(prefix="ack-recipe-order-" + label + "-") as temporary:
        root = Path(temporary)
        for path in sorted(set(recipes) | set(source_paths)):
            entry = entries[path]
            require(entry["type"] == "blob" and entry["mode"] in {"100644", "100755"},
                    "unexpected source type/mode: " + path)
            target = root / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(blobs[entry["gitBlob"]])
        for path, content in ((TEST, test_bytes), (HELPER, helper_bytes)):
            target = root / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(content)
        command = [sys.executable, "-B", str(root / TEST)]
        environment = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
        result = subprocess.run(command, cwd=root, env=environment,
                                capture_output=True, timeout=60)
        log = ("Source revision: " + revision + "\nCommand: " + json.dumps(command)
               + "\nWorking directory: " + str(root) + "\nExit code: "
               + str(result.returncode) + "\n\nSTDOUT\n").encode()
        log += result.stdout + b"\nSTDERR\n" + result.stderr
        name = "recipe-order-" + label + ".log"
        (output / name).write_bytes(log)
        failed_recipe = None
        if label == "before":
            expected = "mach/i386/libem/build.py"
            require(result.returncode == 1, "baseline must fail with exit 1")
            require(result.stdout == b"", "unexpected baseline stdout")
            require(result.stderr.rstrip().endswith(
                ("AssertionError: " + str(root / expected)).encode()),
                "baseline failed for a different reason")
            failed_recipe = expected
        else:
            expected = (str(len(recipes)) + " runtime archive recipes preserve source order "
                        "across reversed directory listings\n").encode()
            require(result.returncode == 0 and result.stdout == expected and result.stderr == b"",
                    "repaired recipes did not produce the exact passing result")
        return {"revision": revision, "exitCode": result.returncode,
                "observedResult": "rejected" if label == "before" else "passed",
                "firstRejectedRecipe": failed_recipe, "recipesSelected": len(recipes),
                "recipesCompleted": 0 if label == "before" else len(recipes),
                "command": command, "log": {"path": name, "bytes": len(log),
                "sha256": digest(log)}, "stdoutSha256": digest(result.stdout),
                "stderrSha256": digest(result.stderr)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", type=Path, default=Path(__file__).resolve().parents[4])
    parser.add_argument("--output", type=Path, default=Path(__file__).resolve().parent)
    args = parser.parse_args()
    repository = args.repository.resolve()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    snapshots = {revision: tree(repository, revision) for revision in (BEFORE, AFTER)}
    potential = {revision: recipe_paths(entries) for revision, entries in snapshots.items()}
    oids = [snapshots[revision][path]["gitBlob"]
            for revision in snapshots for path in potential[revision]]
    oids += [snapshots[AFTER][path]["gitBlob"] for path in (TEST, HELPER)]
    blobs = load_blobs(repository, oids)
    recipes = {revision: [path for path in potential[revision]
                         if b"glob(" in blobs[snapshots[revision][path]["gitBlob"]]]
               for revision in snapshots}
    require(recipes[BEFORE] == recipes[AFTER] and len(recipes[AFTER]) == 28,
            "review changed recipe membership")
    patterns = {revision: {path: glob_patterns(blobs[snapshots[revision][path]["gitBlob"]], path)
                          for path in recipes[revision]} for revision in snapshots}
    require(patterns[BEFORE] == patterns[AFTER], "glob groups differ between pinned recipes")
    all_patterns = sorted({pattern for groups in patterns[AFTER].values() for pattern in groups})
    sources = {revision: matched_sources(entries, all_patterns)
               for revision, entries in snapshots.items()}
    require(sources[BEFORE] == sources[AFTER], "globbed source membership differs")
    require(all(snapshots[BEFORE][path] == snapshots[AFTER][path]
                for path in sources[BEFORE]), "globbed source mode or content differs")
    require(not set(sources[BEFORE]) & set(recipes[BEFORE]), "recipe entered source inventory")
    blobs.update(load_blobs(repository, [snapshots[BEFORE][path]["gitBlob"]
                                        for path in sources[BEFORE]]))
    test_bytes = blobs[snapshots[AFTER][TEST]["gitBlob"]]
    helper_bytes = blobs[snapshots[AFTER][HELPER]["gitBlob"]]
    results = {}
    for label, revision in (("before", BEFORE), ("after", AFTER)):
        results[label] = run_case(repository, revision, snapshots[revision], recipes[revision],
                                 sources[revision], blobs, test_bytes, helper_bytes, output, label)
    inventory = {path: identity(snapshots[BEFORE][path], blobs[snapshots[BEFORE][path]["gitBlob"]])
                 for path in sources[BEFORE]}
    recipe_inventory = {path: {label: identity(snapshots[revision][path],
                       blobs[snapshots[revision][path]["gitBlob"]])
                       for label, revision in (("before", BEFORE), ("after", AFTER))}
                       for path in recipes[AFTER]}
    report = {
        "schemaVersion": 1,
        "status": "passed",
        "capturedAtUtc": datetime.now(timezone.utc).isoformat(),
        "scope": "Independent pinned-source replay of archive recipe discovery order.",
        "replayScript": {"path": Path(__file__).name,
                         "sha256": digest(Path(__file__).read_bytes())},
        "python": sys.version,
        "git": git(repository, "--version").decode().strip(),
        "sourceTrees": {revision: git(repository, "rev-parse", revision + "^{tree}").decode().strip()
                        for revision in snapshots},
        "sharedTest": {"revision": AFTER, "path": TEST,
                       **identity(snapshots[AFTER][TEST], test_bytes)},
        "sharedHelper": {"revision": AFTER, "path": HELPER,
                         **identity(snapshots[AFTER][HELPER], helper_bytes)},
        "recipes": recipe_inventory,
        "globGroupsByRecipe": patterns[AFTER],
        "sourceInventory": {"membershipEqual": True, "modesAndBlobsEqual": True,
                            "files": len(inventory), "entries": inventory},
        "results": results,
        "limits": [
            "No mutable-checkout recipe or source input is used; both cases are materialized from verified Git blobs.",
            "The exact regression and sorting helper are held at the repair revision for both cases; baseline recipes still call their original unsorted glob.",
            "Both cases use the same verified globbed source inventory; the MINIX68K recipe intentionally filters two providers after glob discovery.",
            "The baseline test stops at its first failing recipe; no claim is made that all 28 baseline recipes fail.",
            "Build-rule dependencies are stubbed by the original regression; this does not execute the full build graph, compile objects, create archives, or run target programs.",
            "This verifies forward/reversed enumeration invariance, not full-package or cross-host reproducibility.",
        ],
    }
    (output / "recipe-order-controls.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"status": report["status"], "recipes": len(recipe_inventory),
                      "unchangedGlobbedSources": len(inventory),
                      "before": results["before"]["observedResult"],
                      "after": results["after"]["observedResult"]}))


if __name__ == "__main__":
    main()
