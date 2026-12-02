#!/usr/bin/env python3
"""Rebuild the packaged EM libraries and check their actual member bytes.

Run after scripts/build-wasm.py in a quiet POSIX checkout. The gate preserves
the first build, removes only graph-derived EM member/archive outputs, and asks
Ninja to regenerate the four EM platforms' staged archives with a different
temporary directory. Host tools, generated source inputs and the Wasm package
are retained and checked for changes. --plan-only performs no invalidation.

This measures EM library repeatability with retained native host tools. It is
not a fresh host-tool, whole-distribution, debug-build or cross-host comparison.
"""

import argparse
import base64
from collections import Counter
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path, PurePosixPath
import re
import shlex
import shutil
import signal
import subprocess
import sys
import tarfile
import time


PLATFORMS = ("em22", "em24", "em44", "emvm")
DEFAULT_ROOT = Path(__file__).resolve().parents[1]


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def describe(data):
    return {"bytes": len(data), "sha256": digest(data)}


def file_info(path):
    hasher, size = hashlib.sha256(), 0
    with path.open("rb") as stream:
        for data in iter(lambda: stream.read(1024 * 1024), b""):
            hasher.update(data)
            size += len(data)
    return {"bytes": size, "sha256": hasher.hexdigest()}


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n")


def safe_name(name):
    """The current generated recipes use literal, repository-relative paths."""
    path = PurePosixPath(name)
    require(name != "." and bool(re.fullmatch(r"[A-Za-z0-9_+./-]+", name))
            and not path.is_absolute() and path.as_posix() == name
            and not any(part in ("", ".", "..") for part in path.parts),
            "nonliteral or unsafe generated path: " + repr(name))
    return path


def regular_file(root, name):
    path = root / safe_name(name)
    require(path.is_file() and not path.is_symlink() and path.resolve() == path,
            "missing, nonregular or symlinked input: " + name)
    return path


def generated_file(root, native, name, suffix):
    relative = safe_name(name)
    require(relative.is_relative_to(native) and relative.suffix == suffix,
            "output is outside the selected native build: " + name)
    return regular_file(root, name)


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def read_graph(path, selected):
    # A full-platform graph exceeds 200 MiB. Keep only the selected outputs,
    # and share repeated header/tool dependency names across their records.
    nodes, current = {}, []
    with path.open() as stream:
        for line in stream:
            if line.startswith("build "):
                outputs, separator, remainder = line[6:].partition(" :")
                current = outputs.split()
                if not any(selected(name) for name in current):
                    current = []
                    continue
                require(separator, "unsupported selected Ninja build statement")
                fields = remainder.split()
                require(fields and re.fullmatch(r"\w+", fields[0]), "unsupported selected Ninja rule")
                for name in current:
                    require(name not in nodes, "duplicate Ninja output: " + name)
                    nodes[name] = {"rule": fields[0], "outputs": current,
                                   "dependencies": [sys.intern(value) for value in fields[1:]]}
            elif current and line.startswith(" command="):
                command = shlex.split(line.removeprefix(" command=").strip())
                if len(command) == 2 and command[0] == "sh":
                    for name in current:
                        nodes[name]["recipe"] = command[1]
    return nodes


def make_plan(root, native, payloads):
    """Resolve archive exports and exact ordered members from generated recipes."""
    graph_name = (native / "build.ninja").as_posix()
    graph = regular_file(root, graph_name)
    staging = native / "staging"
    prefix = (staging / "share/ack").as_posix() + "/"
    pattern = re.compile(re.escape(prefix) + "(" + "|".join(PLATFORMS) + r")/[^/]+\.a$")
    nodes = read_graph(graph, pattern.fullmatch)
    raw_names = set()
    for staged, node in nodes.items():
        require(len(node["dependencies"]) == 1, "ambiguous staged archive producer: " + staged)
        raw_names.add(node["dependencies"][0])
    raw_nodes = read_graph(graph, raw_names.__contains__)
    require(set(raw_nodes) == raw_names, "missing archive producer in native graph")
    member_names = {name for node in raw_nodes.values() for name in node["dependencies"] if name.endswith(".o")}
    nodes.update(raw_nodes)
    nodes.update(read_graph(graph, member_names.__contains__))
    archives, members, recipes = [], {}, {}

    def recipe(output):
        require(output in nodes and nodes[output]["rule"] == "rule" and nodes[output]["outputs"] == [output]
                and "recipe" in nodes[output], "missing generated recipe: " + output)
        name = nodes[output]["recipe"]
        path = generated_file(root, native, name, ".sh")
        recipes[name] = file_info(path)
        return name, path.read_text()

    for staged in sorted(nodes):
        match = pattern.fullmatch(staged)
        if not match:
            continue
        generated_file(root, native, staged, ".a")
        require(len(nodes[staged]["dependencies"]) == 1,
                "ambiguous staged archive producer: " + staged)
        raw = nodes[staged]["dependencies"][0]
        generated_file(root, native, raw, ".a")
        require(not PurePosixPath(raw).is_relative_to(staging),
                "archive producer must be outside staging: " + raw)
        export_recipe, export_text = recipe(staged)
        copies = [shlex.split(line) for line in export_text.splitlines() if " cp " in line]
        require(copies == [["(", "cp", "-H", raw, staged, ")"]],
                "unrecognized archive export recipe: " + export_recipe)
        archive_recipe, archive_text = recipe(raw)
        lines = [line for line in archive_text.splitlines() if line.startswith("printf ")]
        require(len(lines) == 1 and ('( archive="' + raw + '"') in archive_text
                and (staging.as_posix() + '/bin/aal qcF "$temporary" "$members"') in archive_text,
                "unrecognized archive member-list recipe: " + archive_recipe)
        arguments = shlex.split(lines[0])
        require(arguments[:2] == ["printf", "%s\\n"] and arguments[-2:] == [">", "$members"],
                "unrecognized archive member-list construction: " + archive_recipe)
        ordered_members = arguments[2:-2]
        require(ordered_members and set(ordered_members) ==
                {name for name in nodes[raw]["dependencies"] if name.endswith(".o")},
                "archive recipe/graph member disagreement: " + raw)
        platform = match[1]
        for output in ordered_members:
            generated_file(root, native, output, ".o")
            require(not PurePosixPath(output).is_relative_to(staging),
                    "library member must be outside staging: " + output)
            if output not in members:
                member_recipe, text = recipe(output)
                commands = [shlex.split(line) for line in text.splitlines() if "/bin/ack " in line]
                require(len(commands) == 1, "unrecognized member compiler recipe: " + member_recipe)
                command = commands[0]
                require(command[:3] == ["(", "ACKDIR=" + staging.as_posix(),
                                        staging.as_posix() + "/bin/ack"]
                        and command[-1] == ")" and command.count("-o") == 1
                        and command[command.index("-o") + 1] == output and "-c" in command
                        and [arg for arg in command if arg in {"-m" + p for p in PLATFORMS}]
                        == ["-m" + platform],
                        "unexpected member compiler/output/platform: " + output)
                source = command[-2]
                regular_file(root, source)
                require(source in nodes[output]["dependencies"] and source != output,
                        "member source is not an independent graph input: " + output)
                members[output] = {"source": source, "platform": platform,
                                   "recipe": member_recipe, "command": command[1:-1]}
            require(members[output]["platform"] == platform, "cross-platform library member: " + output)
        archives.append({"staged": staged, "raw": raw, "platform": platform,
                         "virtual": "/ack/" + PurePosixPath(staged).relative_to(staging).as_posix(),
                         "recipe": archive_recipe, "exportRecipe": export_recipe,
                         "members": ordered_members})

    require({a["platform"] for a in archives} == set(PLATFORMS),
            "the completed native build must include every EM platform")
    require(len({a["raw"] for a in archives}) == len(archives), "duplicate archive producer")
    packaged = {name for name in payloads if re.fullmatch(
        r"/ack/share/ack/(?:em22|em24|em44|emvm)/[^/]+\.a", name)}
    require({a["virtual"] for a in archives} == packaged,
            "packaged EM archives and native graph exports do not agree")
    outputs = set(members) | {a[key] for a in archives for key in ("raw", "staged")}
    require(len(recipes) == len(outputs), "selected outputs do not have distinct generated recipes")
    inputs = {graph_name, "build/ab.ninja", *recipes}
    for name in outputs:
        inputs.update(nodes[name]["dependencies"])
    inputs -= outputs
    require(not outputs.intersection(m["source"] for m in members.values())
            and not outputs.intersection(recipes), "invalidation would remove a source or recipe")
    tracked = subprocess.check_output(["git", "ls-files", "-z", "--", native.as_posix()],
                                      cwd=root, timeout=30).decode().split("\0")
    require(not outputs.intersection(tracked), "invalidation would remove tracked source")
    protected = {name: file_info(regular_file(root, name)) for name in sorted(inputs)}
    return {"graph": graph_name, "nativeBuild": native.as_posix(), "platforms": list(PLATFORMS),
            "archives": archives, "members": members, "recipes": recipes,
            "protectedInputs": protected, "outputs": sorted(outputs)}


def write_selected_graph(root, plan, destination):
    """Keep selected generated nodes verbatim; verified retained inputs are leaves.

    Rebuilding EM libraries in the complete graph would also rerun the Algol
    bootstrap and regenerate its readable EM sources. Those are deliberately
    retained inputs in this comparison. The projected graph keeps every direct
    dependency and original command for the selected nodes, but contains no
    rule capable of regenerating a protected input. Its smaller size also avoids
    loading the complete native graph into Ninja a second and third time.
    """
    expected = {name: row["recipe"] for name, row in plan["members"].items()}
    for row in plan["archives"]:
        expected[row["raw"]] = row["recipe"]
        expected[row["staged"]] = row["exportRecipe"]
    expected_names = set(expected)
    require(expected_names == set(plan["outputs"]), "projected graph output inventory differs")
    seen, commands, header = set(), set(), []
    current, started = None, False
    with regular_file(root, plan["graph"]).open() as source, destination.open("x") as output:
        for line in source:
            if line.startswith("build "):
                started = True
                names = line[6:].partition(" :")[0].split()
                selected = set(names) & expected_names
                current = None
                if selected:
                    require(len(names) == len(selected) == 1, "projected output shares a Ninja rule")
                    current = names[0]
                    require(current not in seen, "duplicate projected output")
                    seen.add(current)
                    output.write(line)
            elif not started:
                header.append(line)
                output.write(line)
            elif current:
                if line.startswith(" command="):
                    require(current not in commands and shlex.split(line.removeprefix(" command=").strip())
                            == ["sh", expected[current]], "projected recipe differs from the original plan")
                    commands.add(current)
                else:
                    require(not line.strip() or line.startswith(" description="),
                            "unsupported selected Ninja rule property")
                output.write(line)
    require("".join(header).strip() == "include build/ab.ninja",
            "native graph header changed; review its projected execution rules")
    require(seen == commands == set(expected), "projected graph omits an output or command")
    return {"path": destination.relative_to(root).as_posix(), "nodes": len(seen),
            **file_info(destination),
            "scope": "Original selected dependency edges and shell recipes; protected inputs are external leaves"}


def check_archive(data, names, member_data):
    """Check V7 archive structure against ordered independent input files.

    The 26-byte header uses two little-endian 16-bit words, high word first,
    for its length. No production archive parser/normalizer is used here.
    """
    require(data[:2] == b"\x2c\xff", "unexpected EM archive magic")
    offset, odd = 2, 0
    for name in names:
        content = member_data(name)
        header = data[offset:offset + 26]
        require(len(header) == 26, "truncated archive header: " + name)
        stored_name = PurePosixPath(name).name.encode("ascii")[:14].ljust(14, b"\0")
        require(header[:14] == stored_name, "archive member name/order changed: " + name)
        size = (int.from_bytes(header[22:24], "little") << 16) | int.from_bytes(header[24:26], "little")
        require(size == len(content), "archive member size changed: " + name)
        offset += 26
        require(data[offset:offset + size] == content, "archive altered member contents: " + name)
        offset += size
        if size % 2:
            require(data[offset:offset + 1] == b"\0", "nonzero or missing archive padding: " + name)
            odd += 1
            offset += 1
    require(offset == len(data), "unexpected trailing archive bytes or member")
    return {"members": len(names), "zeroPaddingBytes": odd}


def package_inventory(package):
    manifest_path = regular_file(package, "manifest.json")
    manifest = json.loads(manifest_path.read_text())
    require(manifest.get("schemaVersion") == 1 and manifest.get("filesystem") == "filesystem.json",
            "unrecognized Wasm package manifest")
    files = {"manifest.json": file_info(manifest_path)}
    for entry in manifest["files"]:
        name = entry["path"]
        require(name not in files and "/" not in name, "duplicate or non-flat package entry")
        info = file_info(regular_file(package, name))
        require(info == {"bytes": entry["bytes"], "sha256": entry["sha256"]},
                "package manifest/file mismatch: " + name)
        files[name] = info
    require(set(files) == {path.name for path in package.iterdir()}, "package contains unlisted entries")
    filesystem = json.loads((package / "filesystem.json").read_text())
    require(filesystem.get("schemaVersion") == 1, "unrecognized package filesystem")
    payloads = {}
    for entry in filesystem["files"]:
        name = entry["path"]
        require(name.startswith("/ack/") and name not in payloads, "duplicate/invalid filesystem path")
        safe_name(name.removeprefix("/ack/"))
        payloads[name] = base64.b64decode(entry["data"], validate=True)
    inventory = {row["path"]: {"bytes": row["bytes"], "sha256": row["sha256"]}
                 for row in manifest["filesystemInventory"]}
    require(len(inventory) == len(manifest["filesystemInventory"]) == manifest["filesystemFileCount"]
            and inventory == {name: describe(data) for name, data in payloads.items()},
            "package filesystem/inventory mismatch")
    return manifest, files, payloads


def manifest_archive_targets(manifest, native):
    """Obtain only literal EM targets before loading the large package payloads."""
    targets, platforms, seen = [], set(), set()
    for row in manifest["filesystemInventory"]:
        path = row["path"]
        require(isinstance(path, str) and path not in seen, "duplicate or invalid manifest filesystem path")
        seen.add(path)
        match = re.fullmatch(r"/ack/share/ack/(em22|em24|em44|emvm)/[^/]+\.a", path)
        if match:
            relative = safe_name(path.removeprefix("/ack/"))
            targets.append((native / "staging" / relative).as_posix())
            platforms.add(match[1])
    require(platforms == set(PLATFORMS), "package manifest must include every EM platform")
    return sorted(targets)


def check_preflight_targets(targets, plan):
    require(targets == sorted(row["staged"] for row in plan["archives"]),
            "preflight targets differ from the completely validated rebuild scope")


def check_preflight_result(probe, text):
    require(not probe["timedOut"], "native archive preflight timed out before any invalidation")
    code = probe["exitCode"]
    detail = "exit " + str(code)
    if isinstance(code, int) and code < 0:
        try:
            detail += " (" + signal.Signals(-code).name + ")"
        except ValueError:
            pass
    require(code == 0, "native archive preflight process failed: " + detail +
            "; no outputs were invalidated; see preflight.log")
    require(text.strip() == "ninja: no work to do.",
            "native archive baseline has pending work; complete its original build first")


def source_guard(root, provenance, manifest):
    require(tuple(manifest["sourceExcludedPaths"]) == provenance.BUILD_PRODUCTS + ("bdos.img",),
            "package changed the established source-provenance exclusions")
    current = provenance.source_metadata(root, excluded_paths=tuple(manifest["sourceExcludedPaths"]))
    expected = manifest["source"]
    require(not expected["dirty"] and not current["dirty"]
            and current["revision"] == expected["revision"]
            and current["sha256"] == expected["sourceTreeSha256"]
            and len(current["files"]) == expected["sourceFileCount"],
            "checkout no longer matches the completed clean-source package")
    return {key: value for key, value in current.items() if key != "files"}


def check_files(base, entries):
    for name, expected in entries.items():
        require(file_info(regular_file(base, name)) == expected, "input changed: " + name)


def check_scheduled_recipes(text, recipes, strict=True):
    planned = []
    for line in text.splitlines():
        match = re.fullmatch(r"\[\d+/\d+\] sh (\S+)", line)
        if match:
            planned.append(match[1])
        else:
            require(not strict, "unexpected rebuild command in Ninja preview")
    require(Counter(planned) == Counter(recipes.keys()),
            "Ninja command set differs from the selected member/archive scope")
    return len(planned)


def retained_staging(before, after, archive_paths):
    previous = {row["path"]: row for row in before["files"]}
    current = {row["path"]: row for row in after["files"]}
    require(set(previous) == set(current), "staged file membership changed during rebuild")
    changes = []
    for name in previous:
        if previous[name] != current[name]:
            require(name in archive_paths, "retained staged file changed: " + name)
            require({key: value for key, value in previous[name].items() if key != "sha256"}
                    == {key: value for key, value in current[name].items() if key != "sha256"},
                    "staged archive size/type/mode changed: " + name)
            changes.append(name)
    return sorted(changes)


def retain_outputs_after_attempt(root, native, output, report):
    """Retain surviving outputs even when compilation or a later guard fails."""
    entries, errors = {}, []
    path = output / "outputs-after-attempt.tar.gz"
    with tarfile.open(path, "w:gz") as archive:
        for name in report["invalidationTargets"]:
            candidate = root / name
            if not candidate.exists() and not candidate.is_symlink():
                entries[name] = {"missing": True}
                continue
            try:
                regular = generated_file(root, native, name, PurePosixPath(name).suffix)
                data = regular.read_bytes()
                entries[name] = describe(data)
                member = tarfile.TarInfo(name)
                member.size, member.mode = len(data), 0o644
                archive.addfile(member, io.BytesIO(data))
            except (OSError, RuntimeError) as error:
                entries[name] = {"error": str(error)}
                errors.append(str(error))
    inventory = output / "outputs-after-attempt.json"
    write_json(inventory, entries)
    report["retainedAfterAttempt"] = {"archive": file_info(path), "inventory": file_info(inventory),
                                       "files": sum("sha256" in entry for entry in entries.values()),
                                       "missing": sum(entry.get("missing", False) for entry in entries.values()),
                                       "errors": errors}
    require(not errors, "some generated outputs could not be preserved after the attempt")


def run_command(command, root, environment, logfile, timeout):
    record = {"argv": command, "cwd": str(root), "timeoutSeconds": timeout,
              "environment": {key: environment.get(key) for key in ("TMP", "TMPDIR", "LC_ALL", "NINJA_STATUS")},
              "log": logfile.name, "exitCode": None, "timedOut": False}
    # Linux exposes current RSS, which distinguishes this parent process from
    # the much larger full-graph Ninja child. This is diagnostic only.
    status = Path("/proc/self/status")
    if status.is_file():
        match = re.search(r"^VmRSS:\s+(\d+) kB$", status.read_text(), re.MULTILINE)
        if match:
            record["parentResidentKiB"] = int(match[1])
    start = time.monotonic()
    with logfile.open("xb") as log:
        process = subprocess.Popen(command, cwd=root, env=environment, stdout=log,
                                   stderr=subprocess.STDOUT, start_new_session=True)

        def signal_group(number):
            try:
                os.killpg(process.pid, number)
            except ProcessLookupError:
                pass  # The entire group may already have exited.

        try:
            record["exitCode"] = process.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            record["timedOut"] = True
            signal_group(signal.SIGTERM)
            try:
                record["exitCode"] = process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                pass
        finally:
            # Reaping the leader does not mean its process group has exited.
            # Stop surviving members before hashing logs or snapshotting outputs,
            # including when the leader was killed before it could clean up.
            if record["timedOut"] or (record["exitCode"] is not None and record["exitCode"] < 0):
                signal_group(signal.SIGKILL)
                record["exitCode"] = process.wait()
    record.update(seconds=round(time.monotonic() - start, 6), output=file_info(logfile))
    return record


def execute(args, root, native, package, output, report):
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(root / "scripts"))
    provenance = load_module("rebuild_provenance", root / "scripts/brickwright_provenance.py")
    manifest_path = regular_file(package, "manifest.json")
    manifest_identity = file_info(manifest_path)
    manifest = json.loads(manifest_path.read_text())
    require(manifest.get("schemaVersion") == 1 and manifest.get("filesystem") == "filesystem.json",
            "unrecognized Wasm package manifest")
    targets = manifest_archive_targets(manifest, native)
    report["source"] = source_guard(root, provenance, manifest)
    staging = root / native / "staging"
    native_before = provenance.staged_inventory(staging)
    require(native_before["sha256"] == manifest["native"]["toolchainSha256"]
            and native_before["fileCount"] == manifest["native"]["toolchainFileCount"]
            and file_info(staging / "bin/ack")["sha256"] == manifest["native"]["ackSha256"],
            "native staging identity does not match the completed package")
    emulator = root / native / "plat/cpm/emu/+emu/emu"
    require(file_info(emulator)["sha256"] == manifest["native"]["emuSha256"],
            "native CP/M reference identity does not match the completed package")
    write_json(output / "native-before.json", native_before)
    report["nativeBefore"] = {key: native_before[key] for key in ("sha256", "fileCount")}
    report["nativeInventory"] = file_info(output / "native-before.json")
    ninja = shutil.which(args.ninja)
    require(ninja is not None, "Ninja executable is unavailable")
    ninja = str(Path(ninja).resolve())
    report["ninja"] = {"path": ninja, **file_info(Path(ninja))}
    graph_name = (native / "build.ninja").as_posix()
    original_graph_identity = file_info(regular_file(root, graph_name))
    report["preflightInputs"] = {"manifest": manifest_identity,
                                  "graph": original_graph_identity, "targets": targets}
    environment = os.environ | {"LC_ALL": "C", "NINJA_STATUS": "[%f/%t] "}
    # Keep the largest Ninja invocation ahead of package decoding and build
    # planning. The complete validation below must bind exactly these targets
    # and fingerprints before it can invalidate any output.
    command = [ninja, "-f", graph_name, "-j", str(args.jobs)]
    probe = run_command(command + ["-n", "-v", *targets], root, environment,
                        output / "preflight.log", min(args.timeout, 60))
    report["commands"].append(probe)
    check_preflight_result(probe, (output / "preflight.log").read_text())

    builder = load_module("rebuild_packager", root / "scripts/build-wasm.py")
    manifest, package_files, payloads = package_inventory(package)
    require(package_files["manifest.json"] == manifest_identity,
            "package manifest changed after the native preflight")
    report["package"] = {"path": str(package), "files": package_files,
                         "filesystemPayloads": len(payloads)}
    plan = make_plan(root, native, payloads)
    check_preflight_targets(targets, plan)
    require(plan["protectedInputs"][graph_name] == original_graph_identity,
            "native graph changed after the preflight")
    write_json(output / "plan.json", plan)
    report["plan"] = file_info(output / "plan.json")
    report["counts"] = {"members": len(plan["members"]), "archives": len(plan["archives"]),
                        "invalidatedOutputs": len(plan["outputs"]),
                        "memberSourceKinds": dict(Counter(PurePosixPath(row["source"]).suffix
                                                          for row in plan["members"].values()))}
    report["normalizer"] = file_info(root / "scripts/build-wasm.py")
    report["rebuildGraph"] = write_selected_graph(root, plan, output / "rebuild.ninja")
    graph_info = {key: report["rebuildGraph"][key] for key in ("bytes", "sha256")}
    command = [ninja, "-f", report["rebuildGraph"]["path"], "-j", str(args.jobs)]

    member_bytes = {name: regular_file(root, name).read_bytes() for name in plan["members"]}
    before_bytes, normalized = dict(member_bytes), {}
    report["baselineArchives"] = []
    for row in plan["archives"]:
        data = regular_file(root, row["raw"]).read_bytes()
        require(regular_file(root, row["staged"]).read_bytes() == data,
                "staged archive differs from producer: " + row["staged"])
        structure = check_archive(data, row["members"], member_bytes.__getitem__)
        require(builder.canonical_archive(data) == payloads[row["virtual"]],
                "packaged archive differs from normalized native archive: " + row["virtual"])
        check_archive(payloads[row["virtual"]], row["members"], member_bytes.__getitem__)
        before_bytes[row["raw"]] = before_bytes[row["staged"]] = data
        normalized[row["raw"]] = builder.canonical_archive(data)
        report["baselineArchives"].append({"path": row["raw"], **structure, **describe(data)})
    report["before"] = {name: describe(data) for name, data in sorted(before_bytes.items())}
    require(set(before_bytes) == set(plan["outputs"]), "incomplete invalidation snapshot")
    if args.plan_only:
        report["status"] = "planned"
        return

    baseline = output / "baseline"
    baseline.mkdir()
    for name in ("manifest.json", "filesystem.json"):
        shutil.copyfile(package / name, baseline / name)
    snapshot = baseline / "native-members-and-archives.tar.gz"
    with tarfile.open(snapshot, "w:gz") as archive:
        for name in sorted(set(plan["members"]) | {row["raw"] for row in plan["archives"]}):
            archive.add(regular_file(root, name), arcname=name, recursive=False)
    with tarfile.open(snapshot, "r:gz") as archive:
        expected = set(plan["members"]) | {row["raw"] for row in plan["archives"]}
        require(len(archive.getnames()) == len(expected) and set(archive.getnames()) == expected,
                "baseline snapshot has incorrect membership")
        for name in sorted(expected):
            require(archive.extractfile(name).read() == before_bytes[name],
                    "baseline snapshot does not preserve input bytes: " + name)
    report["baselineSnapshot"] = file_info(snapshot)
    write_json(output / "summary.json", report)
    source_guard(root, provenance, manifest)
    check_files(root, plan["protectedInputs"])
    check_files(root, report["before"])
    check_files(package, package_files)
    retained_staging(native_before, provenance.staged_inventory(staging), set())
    check_files(root, {report["rebuildGraph"]["path"]: graph_info})

    # Validate the entire deletion set again before removing a single output.
    for name in plan["outputs"]:
        generated_file(root, native, name, PurePosixPath(name).suffix)
    report["invalidated"] = []
    report["invalidationTargets"] = plan["outputs"]
    try:
        for name in plan["outputs"]:
            (root / name).unlink()
            report["invalidated"].append(name)
        report["allAbsentAfterInvalidation"] = all(not (root / name).exists() for name in plan["outputs"])
        require(report["allAbsentAfterInvalidation"], "selected outputs reappeared during invalidation")
    finally:
        write_json(output / "summary.json", report)
    temporary = output / "different-compiler-temporaries"
    temporary.mkdir()
    environment.update(TMP=str(temporary), TMPDIR=str(temporary))
    preview = run_command(command + ["-n", "-v", *targets], root, environment,
                          output / "rebuild-preview.log", min(args.timeout, 60))
    report["commands"].append(preview)
    require(preview["exitCode"] == 0 and not preview["timedOut"], "Ninja rebuild preview failed")
    report["scheduledRecipes"] = check_scheduled_recipes(
        (output / "rebuild-preview.log").read_text(), plan["recipes"])
    print("Rebuilding %d EM members and %d archives; log: %s" %
          (len(member_bytes), len(plan["archives"]), output / "rebuild.log"), flush=True)
    rebuilt = run_command(command + ["-v", *targets], root, environment, output / "rebuild.log", args.timeout)
    report["commands"].append(rebuilt)
    write_json(output / "summary.json", report)
    require(rebuilt["exitCode"] == 0 and not rebuilt["timedOut"], "bounded EM library rebuild failed")
    report["executedRecipes"] = check_scheduled_recipes(
        (output / "rebuild.log").read_text(), plan["recipes"], strict=False)
    report["freshRegenerationProven"] = True
    source_guard(root, provenance, manifest)
    check_files(root, plan["protectedInputs"])
    check_files(package, package_files)
    check_files(root, {report["rebuildGraph"]["path"]: graph_info})
    require(file_info(emulator)["sha256"] == manifest["native"]["emuSha256"],
            "retained native CP/M reference changed")
    native_after = provenance.staged_inventory(staging)
    archive_paths = {PurePosixPath(row["staged"]).relative_to(native / "staging").as_posix()
                     for row in plan["archives"]}
    changes = retained_staging(native_before, native_after, archive_paths)
    write_json(output / "native-after.json", native_after)
    report["nativeAfter"] = {key: native_after[key] for key in ("sha256", "fileCount")}
    report["nativeAfter"].update(changedRawArchives=changes,
                                 inventory=file_info(output / "native-after.json"))
    require(file_info(snapshot) == report["baselineSnapshot"], "baseline snapshot changed")
    fresh_members = {name: regular_file(root, name).read_bytes() for name in member_bytes}
    report["memberComparisons"] = [
        {"path": name, "equal": data == member_bytes[name], "before": describe(member_bytes[name]),
         "after": describe(data)} for name, data in sorted(fresh_members.items())]
    report["archiveComparisons"] = []
    after_path = output / "rebuilt-archives.tar.gz"
    with tarfile.open(after_path, "w:gz") as retained:
        for row in plan["archives"]:
            path = regular_file(root, row["raw"])
            retained.add(path, arcname=row["raw"], recursive=False)
            data = path.read_bytes()
            result = {"path": row["raw"], "virtual": row["virtual"], "passed": False}
            report["archiveComparisons"].append(result)
            try:
                result.update(check_archive(data, row["members"], fresh_members.__getitem__))
                canonical = builder.canonical_archive(data)
                result.update(rawEqual=data == before_bytes[row["raw"]],
                              normalizedEqual=canonical == normalized[row["raw"]],
                              packagedEqual=canonical == payloads[row["virtual"]],
                              stagedEqualsRaw=regular_file(root, row["staged"]).read_bytes() == data,
                              before=describe(before_bytes[row["raw"]]), after=describe(data),
                              normalized=describe(canonical))
                result["passed"] = all(result[key] for key in
                                       ("normalizedEqual", "packagedEqual", "stagedEqualsRaw"))
            except (OSError, RuntimeError) as error:
                result["error"] = str(error)
    report["rebuiltArchives"] = file_info(after_path)
    report["counts"].update(membersEqual=sum(row["equal"] for row in report["memberComparisons"]),
                            archivesPassed=sum(row["passed"] for row in report["archiveComparisons"]))
    require(all(row["equal"] for row in report["memberComparisons"])
            and all(row["passed"] for row in report["archiveComparisons"]),
            "rebuilt EM members or normalized archive payloads differ")
    report["status"] = "passed"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=DEFAULT_ROOT)
    parser.add_argument("--native-build", type=Path, default=Path(".obj/wasm/native"))
    parser.add_argument("--package", type=Path, default=Path(".obj/wasm/package"))
    parser.add_argument("--output", type=Path, default=Path(".obj/wasm/em-library-rebuild"))
    parser.add_argument("--jobs", type=int, default=4)
    parser.add_argument("--timeout", type=int, default=900)
    parser.add_argument("--ninja", default="ninja")
    parser.add_argument("--plan-only", action="store_true", help="verify and record scope without deleting outputs")
    args = parser.parse_args(argv)
    if os.name != "posix":
        parser.error("EM24/EM44 and this archive-rebuild gate require a POSIX host")
    if not 1 <= args.jobs <= 64 or not 1 <= args.timeout <= 3600:
        parser.error("--jobs must be 1..64 and --timeout must be 1..3600 seconds")
    root = args.source.resolve()
    native_path = (root / args.native_build).resolve()
    package = (root / args.package).resolve()
    output = (root / args.output).resolve()
    if not native_path.is_relative_to(root / ".obj") or native_path == root / ".obj":
        parser.error("--native-build must be a directory below the source checkout's .obj")
    if (not output.is_relative_to(root / ".obj") or output == root / ".obj"
            or output.is_relative_to(native_path) or native_path.is_relative_to(output)
            or output.is_relative_to(package) or package.is_relative_to(output)):
        parser.error("--output must be below .obj and separate from the native build and package")
    if output.exists():
        parser.error("--output already exists; choose a fresh directory to preserve evidence")
    output.mkdir(parents=True)
    report = {"schemaVersion": 1, "status": "running", "root": str(root),
              "test": {"path": str(Path(__file__).resolve()), **file_info(Path(__file__))},
              "scope": "Fresh EM library member and normalized archive bytes against the packaged filesystem",
              "limits": ["Native host tools and generated source inputs are retained.",
                         "The existing Wasm package is verified but not rebuilt or rewritten.",
                         "Raw archive metadata, debug builds and cross-host repeatability are outside this gate."],
              "commands": [], "errors": []}
    try:
        execute(args, root, PurePosixPath(native_path.relative_to(root).as_posix()), package, output, report)
    except (OSError, RuntimeError, ValueError, KeyError, subprocess.SubprocessError) as error:
        report["status"] = "failed"
        report["errors"].append(str(error))
    finally:
        if report.get("invalidationTargets"):
            try:
                retain_outputs_after_attempt(root, PurePosixPath(native_path.relative_to(root).as_posix()),
                                             output, report)
            except (OSError, RuntimeError) as error:
                report["status"] = "failed"
                report["errors"].append("after-attempt evidence: " + str(error))
        write_json(output / "summary.json", report)
    print(json.dumps({key: report[key] for key in ("status", "counts", "errors") if key in report}, indent=2))
    return 0 if report["status"] in ("passed", "planned") else 1


if __name__ == "__main__":
    raise SystemExit(main())
