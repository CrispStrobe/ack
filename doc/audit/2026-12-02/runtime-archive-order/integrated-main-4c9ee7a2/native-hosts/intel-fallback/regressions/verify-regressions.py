#!/usr/bin/env python3
"""Recheck retained Intel-macOS regression bytes without running ACK or tests.

The separate host/job audit establishes the actual Intel runner, clean initial
checkout and successful complete job. This verifier covers only the four
retained regression groups below, even if another original Mac check failed.
"""

import argparse
import ast
from dataclasses import dataclass
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import subprocess
import tarfile
import zipfile


SOURCE = "4c9ee7a2d19df66f12568a034bdc3f3c14e91806"
SOURCE_TREE = "e27db8a8af3c55047fb039f924e5cc19737e8903"
HEAD = "6df1088d7a900462bd31a48e5c67f5a37b7d962b"
RUN = 46979284131
BRANCH = "ci/macos-intel-4c9ee7a2-20261202"
COMMON_EXCLUSIONS = [".obj", ".ninja_log", "compile_commands.json", "bdos.img"]
SOURCE_MESSAGE = re.compile(rb" mes 4,(-?\d+),('(?:[^'\\]|\\.)*')")
DEBUG_FILE = re.compile(rb" mes 13,('(?:[^'\\]|\\.)*'),(100|132),0")
HEADER22 = bytes((173, 0, 159, 122, 122, 122, 255))
HEADER44 = bytes((173, 0, 159, 122, 124, 124, 255))


def require(condition, message):
    if not condition:
        raise ValueError(message)


def record(data):
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def unique(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "duplicate JSON key: " + key)
        result[key] = value
    return result


def parse(data):
    return json.loads(data, object_pairs_hook=unique)


def recorded_file(entry):
    require(isinstance(entry["path"], str) and entry["path"]
            and isinstance(entry["bytes"], int) and entry["bytes"] >= 0
            and re.fullmatch(r"[0-9a-f]{64}", entry["sha256"]), "recorded file identity")


def tool_hashes(entries):
    require(entries and all(isinstance(path, str) and path
                            and re.fullmatch(r"[0-9a-f]{64}", digest)
                            for path, digest in entries.items()), "recorded tool hashes")


def staged_tool_roles(entries, names):
    tool_hashes(entries)
    roles = {}
    parents = set()
    for path, digest in entries.items():
        parsed = PurePosixPath(path)
        require(parsed.is_absolute() and parsed.name in names and parsed.name not in roles,
                "unexpected or duplicate staged tool role")
        require(parsed.parent.parts[-2:] == ("lib", "ack"), "resolved staged tool directory")
        parents.add(parsed.parent.as_posix())
        roles[parsed.name] = {"path": path, "sha256": digest}
    require(set(roles) == set(names) and len(parents) == 1, "complete staged tool roles")
    return roles


def relative(path):
    require(isinstance(path, str) and path and "\\" not in path and "\0" not in path,
            "invalid relative path")
    p = PurePosixPath(path)
    require(not p.is_absolute() and all(part not in ("", ".", "..") for part in path.split("/")),
            "unsafe relative path: " + path)
    return path


def em_filename(token):
    value = ast.literal_eval("b" + token.decode("ascii"))
    require(isinstance(value, bytes) and value.endswith(b"\0") and b"\0" not in value[:-1],
            "invalid EM filename string")
    return os.fsdecode(value[:-1])


def final_source(decoded):
    lines = decoded.replace(b"\r\n", b"\n").splitlines()
    indexes = [i for i, line in enumerate(lines) if line.startswith(b" mes 4,")]
    require(indexes == [len(lines) - 1], "expected one final source message")
    match = SOURCE_MESSAGE.fullmatch(lines[-1])
    require(match is not None, "invalid source message")
    return {"file": em_filename(match[2]), "lines": int(match[1])}, lines


def literal(node, names):
    if isinstance(node, ast.Constant):
        return node.value
    if isinstance(node, ast.Name):
        return names[node.id]
    if isinstance(node, (ast.Tuple, ast.List)):
        values = [literal(value, names) for value in node.elts]
        return tuple(values) if isinstance(node, ast.Tuple) else values
    if isinstance(node, ast.Dict):
        return {literal(key, names): literal(value, names) for key, value in zip(node.keys, node.values)}
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        return literal(node.left, names) + literal(node.right, names)
    raise ValueError("unsupported pinned fixture expression: " + ast.dump(node))


class Audit:
    def __init__(self, repo):
        self.repo = repo
        self.inputs = {}
        self.git_cache = {}
        helper = repo / "doc/audit/2026-12-02/runtime-archive-order/verify_artifact.py"
        specification = importlib.util.spec_from_file_location("ack_retained_byte_primitives", helper)
        self.primitives = importlib.util.module_from_spec(specification)
        specification.loader.exec_module(self.primitives)
        self.primitives.REPO = repo
        self.helper = {"path": helper.relative_to(repo).as_posix(), **record(helper.read_bytes())}
        self.source_inventory, _ = self.primitives.source_inventory(COMMON_EXCLUSIONS, SOURCE)
        require(self.source_inventory["files"] == 9148, "pinned source leaf count")
        actual_tree = subprocess.check_output(
            ["git", "-C", str(repo), "rev-parse", SOURCE + "^{tree}"], text=True).strip()
        require(actual_tree == SOURCE_TREE, "pinned source tree")

    def git(self, path):
        if path not in self.git_cache:
            data = subprocess.check_output(["git", "-C", str(self.repo), "show", SOURCE + ":" + path])
            self.git_cache[path] = data
            self.inputs[path] = record(data)
        return self.git_cache[path]

    def constants(self, path, selected):
        result = {}
        for statement in ast.parse(self.git(path)).body:
            if isinstance(statement, ast.Assign) and len(statement.targets) == 1:
                target = statement.targets[0]
                if isinstance(target, ast.Name) and target.id in selected:
                    result[target.id] = literal(statement.value, result)
        require(set(result) == set(selected), "pinned fixture definitions missing")
        return result

    def source(self, checkout, exclusions):
        require(checkout["repository"] == "https://github.com/CrispStrobe/ack"
                and checkout["revision"] == SOURCE and checkout["dirty"] is False
                and checkout["changedPaths"] == [], "clean exact source receipt")
        require(checkout["excludedPaths"] == exclusions, "source exclusion contract")
        require(checkout["sha256"] == self.source_inventory["sha256"], "independent Git source digest")

    def inventory(self, data, checkout, exclusions):
        inventory = parse(data)
        self.source(inventory, exclusions)
        require({key: value for key, value in inventory.items() if key != "files"} == checkout,
                "source inventory/checkout receipt identity")
        files = inventory["files"]
        require(len(files) == self.source_inventory["files"]
                and len({entry["path"] for entry in files}) == len(files), "source inventory membership")
        digest = hashlib.sha256(json.dumps(files, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
        require(digest == self.source_inventory["sha256"], "canonical retained source inventory")


class Artifact:
    def __init__(self, path, metadata, name, primitives):
        matches = [entry for entry in metadata["artifacts"] if entry["name"] == name]
        require(len(matches) == 1, "missing or duplicated artifact: " + name)
        expected = matches[0]
        require(expected["workflow_run"]["id"] == RUN
                and expected["workflow_run"]["head_sha"] == HEAD
                and expected["workflow_run"]["head_branch"] == BRANCH
                and expected["expired"] is False, "artifact workflow identity")
        require(expected["digest"].startswith("sha256:"), "API artifact digest algorithm")
        data = path.read_bytes()
        require(record(data) == {"bytes": expected["size_in_bytes"],
                                 "sha256": expected["digest"].removeprefix("sha256:")},
                "download/API artifact identity")
        self.identity = {"id": expected["id"], "name": name, **record(data)}
        self.files = {}
        self.references = 0
        self.referenced_paths = set()
        self.primitives = primitives
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            names = archive.namelist()
            require(len(names) == len(set(names)) and archive.testzip() is None, "ZIP uniqueness/CRC")
            for item in archive.infolist():
                if item.is_dir():
                    relative(item.filename.rstrip("/"))
                    require(item.file_size == 0, "nonempty directory entry")
                    continue
                relative(item.filename)
                require(stat.S_IFMT(item.external_attr >> 16) in (0, stat.S_IFREG),
                        "nonregular artifact entry")
                self.files[item.filename] = archive.read(item)

    def get(self, path):
        relative(path)
        require(path in self.files, "missing retained file: " + path)
        return self.files[path]

    def json(self, path):
        return parse(self.get(path))

    def ref(self, prefix, entry):
        name = prefix + relative(entry["path"])
        data = self.get(name)
        self.primitives.verify(data, entry, name)
        self.references += 1
        self.referenced_paths.add(name)
        return data

    def streams(self, prefix, command):
        require(command["exitCode"] == 0 and command.get("timedOut", False) is False,
                "unsuccessful retained command")
        return self.ref(prefix, command["stdout"]), self.ref(prefix, command["stderr"])


def optimizer(audit, artifact):
    report = artifact.json("qualification.json")
    require(report["schemaVersion"] == 1 and report["status"] == "passed", "optimizer status")
    audit.source(report["sourceCheckout"], COMMON_EXCLUSIONS)
    roles = staged_tool_roles(report["tools"], {"em_encode", "em_decode", "em_opt", "em_opt2"})
    constants = audit.constants("scripts/test-em-opt-binary.py", {"SOURCE", "PAYLOAD"})
    fixture, payload = constants["SOURCE"].encode(), constants["PAYLOAD"]
    require(artifact.get("input.e") == fixture and report["fixtureSha256"] == record(fixture)["sha256"],
            "optimizer pinned fixture")
    require(report["payloadHex"] == payload.hex(), "optimizer payload identity")
    encoded = artifact.ref("", report["encodedFixture"])
    require(report["encodedFixture"]["path"] == "input.k" and encoded.count(payload) == 1,
            "optimizer encoded fixture")
    data_symbol = bytes((244, 127)) + b"payload"
    proc_symbol = bytes((249, 125)) + b"probe"
    exports = [bytes((159, 128)) + first + second + bytes((255,))
               for first, second in ((data_symbol, proc_symbol), (proc_symbol, data_symbol))]

    def compare(plain, library):
        require(plain.startswith(HEADER22) and library.startswith(HEADER22), "optimizer compact header")
        require(plain.count(payload) == library.count(payload) == 1, "optimizer binary payload")
        suffix = library[len(HEADER22):]
        matched = [message for message in exports if suffix.startswith(message)]
        require(len(matched) == 1, "optimizer required export record")
        require(library[:len(HEADER22)] + suffix[len(matched[0]):] == plain, "optimizer actual byte equality")

    require(len(report["cells"]) == 4, "optimizer cell membership")
    positive_stdout = []
    selected = []
    for index, cell in enumerate(report["cells"]):
        optimizer_index, input_mode = divmod(index, 2)
        mode = ("filename", "stdin")[input_mode]
        require(cell["status"] == "passed" and cell["inputMode"] == mode
                and cell["byteIdentityExceptExportMessage"] is True
                and cell["decoderEncoderRoundtrip"] is True, "optimizer cell contract")
        require(cell["optimizer"] == roles[("em_opt", "em_opt2")[optimizer_index]]["path"],
                "optimizer distinct default selection/order")
        if input_mode == 0:
            selected.append(cell["optimizer"])
        else:
            require(cell["optimizer"] == selected[-1], "optimizer input-mode pairing")
        stem = PurePosixPath(cell["optimizer"]).stem
        label = f"{optimizer_index}-{stem}-{mode}"
        outputs = {}
        for route in ("ordinary", "library"):
            expected_path = label + "-" + route + ".m"
            require(cell[route]["path"] == expected_path, "optimizer output path")
            data = artifact.ref("", cell[route])
            require(artifact.get(expected_path[:-2] + ".roundtrip.k") == data, "optimizer retained roundtrip")
            artifact.get(expected_path[:-2] + ".e")
            outputs[route] = data
            positive_stdout.append(record(data))
        plain, library = outputs["ordinary"], outputs["library"]
        compare(plain, library)
    controls = report["negativeControls"]
    require([row["name"] for row in controls] == ["lf-to-crlf", "sub-as-eof"], "optimizer negative membership")
    mutations = [library.replace(b"\x0a", b"\x0d\x0a"), library.split(b"\x1a", 1)[0]]
    for row, changed in zip(controls, mutations):
        require(row["status"] == "rejected-as-required" and row["failure"], "optimizer rejection status")
        require(row["artifact"]["path"] == "negative-" + row["name"] + ".m"
                and artifact.ref("", row["artifact"]) == changed and changed != library,
                "optimizer exact negative bytes")
        rejected = False
        try:
            compare(plain, changed)
        except ValueError:
            rejected = True
        require(rejected, "optimizer byte oracle accepted negative control")
        if row["decoderExitCode"] == 0 and row["reencoderExitCode"] == 0:
            require(artifact.get("negative-" + row["name"] + ".roundtrip.k") != library,
                    "optimizer negative roundtrip became valid library")
    commands = report["commands"]
    require(27 <= len(commands) <= 29 and all(row["exitCode"] == 0 for row in commands[:25]),
            "optimizer positive command coverage")
    require(commands[0]["command"] == [roles["em_encode"]["path"], "input.e", "input.k"],
            "optimizer initial encoder role")
    for index, cell in enumerate(report["cells"]):
        cell_commands = commands[1 + 6 * index:7 + 6 * index]
        for route_index, route in enumerate(("ordinary", "library")):
            command = cell_commands[route_index]
            expected_prefix = [cell["optimizer"], *(["-L"] if route == "library" else [])]
            if cell["inputMode"] == "filename":
                require(command["command"][:-1] == expected_prefix
                        and command["command"][-1].endswith("/input.k")
                        and command["stdinBytes"] is None, "optimizer filename command binding")
            else:
                require(command["command"] == expected_prefix and command["stdinBytes"] == len(encoded),
                        "optimizer stdin command binding")
            decode, encode = cell_commands[2 + 2 * route_index:4 + 2 * route_index]
            compact_path = cell[route]["path"]
            readable_path, roundtrip_path = compact_path[:-2] + ".e", compact_path[:-2] + ".roundtrip.k"
            require(len(decode["command"]) == 3 and decode["command"][0] == roles["em_decode"]["path"]
                    and decode["command"][1].endswith("/" + compact_path)
                    and decode["command"][2].endswith("/" + readable_path), "optimizer decoder role/binding")
            require(encode["command"] == [roles["em_encode"]["path"], decode["command"][2],
                                           decode["command"][2].removesuffix(".e") + ".roundtrip.k"]
                    and encode["command"][2].endswith("/" + roundtrip_path), "optimizer reencoder role/binding")
    observed = [{"bytes": row["stdoutBytes"], "sha256": row["stdoutSha256"]}
                for row in commands[:25] if row["command"][0] in selected]
    require(observed == positive_stdout, "optimizer recorded stdout/output binding")
    cursor = 25
    for row in controls:
        require(commands[cursor]["exitCode"] == row["decoderExitCode"]
                and commands[cursor]["command"][0] == roles["em_decode"]["path"], "negative decoder role/status")
        cursor += 1
        if row["decoderExitCode"] == 0:
            require(row["reencoderExitCode"] is not None
                    and commands[cursor]["exitCode"] == row["reencoderExitCode"]
                    and commands[cursor]["command"][0] == roles["em_encode"]["path"], "negative reencoder role/status")
            cursor += 1
        else:
            require(row["reencoderExitCode"] is None, "unexpected negative reencoder")
    require(cursor == len(commands), "optimizer negative command membership")
    return {"cells": 4, "ordinaryLibraryComparisons": 4, "retainedRoundtripComparisons": 8,
            "requiredRejections": 2, "commands": len(commands), "tools": report["tools"], "toolRoles": roles,
            "limits": ["Native optimizer/codec binaries are not retained in this artifact.",
                       "Some command stdout/stderr are recorded only as hashes/text; the retained compact outputs are rehashed."]}


def c_source(audit, artifact):
    prefix = "source/"
    report = artifact.json(prefix + "qualification.json")
    require(report["status"] == "passed" and report["passed"] is True
            and "fatalError" not in report and set(report["compilers"]) == {"candidate"}, "C metadata status/scope")
    exclusions = COMMON_EXCLUSIONS + [".obj/em-library-reproducibility/source"]
    audit.source(report["sourceCheckout"], exclusions)
    roles = staged_tool_roles(report["tools"], {"em_cemcom.ansi", "em_encode", "em_decode"})
    require(report["compilers"]["candidate"] == roles["em_cemcom.ansi"]["path"], "default C compiler role")
    audit.inventory(artifact.get(prefix + "source-inventory.json"), report["sourceCheckout"], exclusions)
    constants = audit.constants("scripts/test-c-source-metadata.py", {"FUNCTION", "FIXTURES", "MODELS", "MODES"})
    fixtures, models, modes = constants["FIXTURES"], constants["MODELS"], constants["MODES"]
    require(set(report["fixtures"]) == set(fixtures), "C fixture membership")
    expected_ids = []
    paired = {}
    for fixture, (text, logical, count, logical_debug) in fixtures.items():
        paths = [f"inputs/{fixture}/first.i", f"inputs/{fixture}/different-location/second-input.i"]
        fixture_receipt = report["fixtures"][fixture]
        require(fixture_receipt["logicalFile"] == logical and fixture_receipt["lines"] == count
                and [row["path"] for row in fixture_receipt["inputs"]] == paths, "C fixture expectation")
        for item in fixture_receipt["inputs"]:
            require(artifact.ref(prefix, item) == text.encode("ascii"), "C pinned fixture bytes")
        for word, pointer in models:
            model = str(word) + str(pointer)
            for mode, flags in modes.items():
                for index, path in enumerate(paths):
                    expected_ids.append(f"{fixture}/{model}/{mode}/{index}")
    require([row["id"] for row in report["cells"]] == expected_ids and len(expected_ids) == 90,
            "complete ordered C metadata cells")
    suffix_names = set()
    for row in report["cells"]:
        fixture, model, mode, input_index = row["id"].split("/")
        index = int(input_index)
        text, logical, count, logical_debug = fixtures[fixture]
        word, pointer = int(model[0]), int(model[1])
        input_path = f"inputs/{fixture}/" + ("first.i" if index == 0 else "different-location/second-input.i")
        directory = f"candidate/{fixture}/{model}/{mode}/{index}/"
        require(row["compiler"] == "candidate" and row["fixture"] == fixture and row["model"] == model
                and row["mode"] == mode and row["passed"] is True and row["errors"] == []
                and row["compileExitCode"] == 0, "C metadata cell status")
        require(row["input"]["path"] == input_path and artifact.ref(prefix, row["input"]) == text.encode("ascii"),
                "C metadata cell input")
        expected = {"file": logical or input_path, "lines": count}
        require(row["expectedSource"] == expected, "C independent logical-source expectation")
        size_flag = (f"-Vw{word}.{word}i{word}.{word}p{pointer}.{word}s2.2"
                     f"l4.{word}f4.{word}d8.{word}x8.{word}")
        require(row["arguments"] == [size_flag, *modes[mode], input_path, directory + "program.k"],
                "C compiler model/mode arguments")
        require(row["output"]["path"] == directory + "program.k"
                and row["decoded"]["path"] == directory + "program.e", "C retained output paths")
        compact, decoded = artifact.ref(prefix, row["output"]), artifact.ref(prefix, row["decoded"])
        actual, lines = final_source(decoded)
        require(actual == row["actualSource"] == expected, "C actual source record")
        require(lines[0] == f" mes 2,{word},{pointer}".encode(), "C model header")
        final = lines[-1] + b"\n"
        suffix_dir = "suffixes/" + hashlib.sha256(final).hexdigest() + "/"
        suffix_names.add(suffix_dir)
        require(artifact.get(prefix + suffix_dir + "message.e") == b" mes 2,4,4\n" + final,
                "C retained encoded suffix source")
        encoded = artifact.get(prefix + suffix_dir + "message.k")
        require(encoded.startswith(HEADER44) and len(encoded) > len(HEADER44), "C suffix header")
        suffix = encoded[len(HEADER44):]
        require(compact.endswith(suffix) and hashlib.sha256(compact[:-len(suffix)]).hexdigest() == row["prefixSha256"],
                "C compact suffix and prefix binding")
        debug = [[em_filename(match[1]), int(match[2])] for line in lines[:-1]
                 if (match := DEBUG_FILE.fullmatch(line))]
        expected_debug = [[input_path, 100], *[[name, 132] for name in logical_debug]] if mode == "debug" else []
        require(row["debugFiles"] == debug == expected_debug, "C preserved debug filename contract")
        require(any(line.startswith(b" fil ") for line in lines[:-1]) == (mode != "no-lines"),
                "C line-instruction mode")
        paired[(fixture, model, mode, index)] = (compact, lines[:-1], actual)
    comparisons = []
    for fixture, (_, logical, _, _) in fixtures.items():
        for word, pointer in models:
            model = str(word) + str(pointer)
            for mode in modes:
                if not logical:
                    continue
                left, right = [paired[(fixture, model, mode, index)] for index in range(2)]
                if mode == "debug":
                    def without_nso(lines):
                        return [line for line in lines if not
                                ((match := DEBUG_FILE.fullmatch(line)) and match[2] == b"100")]
                    require(without_nso(left[1]) == without_nso(right[1]) and left[2] == right[2],
                            "C paired decoded debug comparison")
                else:
                    require(left[0] == right[0], "C paired physical-input compact bytes")
                comparisons.append({"name": "two physical inputs: " + "/".join((fixture, model, mode)),
                                    "passed": True, "scope": "decoded except N_SO" if mode == "debug" else "compact bytes"})
    comparisons.append({"name": "tools unchanged during qualification", "passed": True})
    require(report["comparisons"] == comparisons, "C comparison membership/status")
    require(report["summary"] == {"candidate": {"cells": 90, "passed": 90, "failed": 0},
                                  "comparisons": {"checks": 37, "passed": 37, "failed": 0}}, "C summary")
    require(len(suffix_names) == 6 and len(report["commands"]) == 186, "C command/suffix completeness")
    expected_streams = {}
    for row in report["cells"]:
        directory = row["output"]["path"].removesuffix("program.k")
        expected_streams[directory + "compile.stdout"] = ("compile", row)
        expected_streams[directory + "decode.stdout"] = ("decode", row)
    for directory in suffix_names:
        expected_streams[directory + "encode.stdout"] = ("encode", directory)
    require(len({row["stdout"]["path"] for row in report["commands"]}) == 186
            and {row["stdout"]["path"] for row in report["commands"]} == set(expected_streams),
            "C exact command/output membership")
    for command in report["commands"]:
        stdout, _ = artifact.streams(prefix, command)
        require(command["command"][0] in report["tools"], "C command tool inventory")
        name = command["stdout"]["path"]
        require(command["stderr"]["path"] == name.removesuffix(".stdout") + ".stderr",
                "C paired command stream paths")
        kind, item = expected_streams[name]
        argv = command["command"]
        if kind == "compile":
            require(argv == [report["compilers"]["candidate"], *item["arguments"]], "C retained compile command")
        elif kind == "decode":
            require(len(argv) == 2 and argv[0] == roles["em_decode"]["path"]
                    and argv[1].endswith("/" + item["output"]["path"])
                    and stdout == artifact.ref(prefix, item["decoded"]), "C decoder command/output binding")
        else:
            require(len(argv) == 3 and argv[0] == roles["em_encode"]["path"]
                    and argv[1].endswith("/" + item + "message.e")
                    and argv[2].endswith("/" + item + "message.k"), "C suffix encoder command")
    return {"candidateCells": 90, "pairedCompactComparisons": 24, "pairedDebugComparisons": 12,
            "recordedToolStabilityObservation": 1, "comparisons": 37, "commands": 186,
            "tools": report["tools"], "toolRoles": roles,
            "limits": ["No baseline compiler is selected by this Mac job; no retained baseline-failure claim.",
                       "The final recorded tool-stability check is a CI observation; tool binaries are absent.",
                       "Debug N_SO remains physical; no debug-build or whole-package reproducibility claim."]}


@dataclass(frozen=True)
class Member:
    name: str
    data: bytes
    symbol: str = ""


def uint(value, size):
    return value.to_bytes(size, "little")


def object_member(name, symbol):
    strings = symbol.encode() + b"\0"
    header = b"".join(uint(value, 2) for value in (0x0202, 0, 0, 0, 0, 1)) + uint(0, 4) + uint(len(strings), 4)
    return Member(name, header + uint(32, 4) + uint(0x0081, 2) + uint(0, 2) + uint(0x1234, 4) + strings, symbol)


def expected_archive(members):
    symbols = [member for member in members if member.symbol]
    strings = b"".join(member.symbol.encode() + b"\0" for member in symbols)
    strings += b"\0" * (len(strings) % 2)
    position = 2 + (26 + 8 + 8 * len(symbols) + len(strings) if symbols else 0)
    index, string_offset = uint(len(symbols), 4), 0
    for member in members:
        if member.symbol:
            index += uint(string_offset, 4) + uint(position, 4)
            string_offset += len(member.symbol) + 1
        position += 26 + len(member.data) + len(member.data) % 2
    index += uint(len(strings), 4) + strings
    all_members = ([Member("__.SYMDEF", index)] if symbols else []) + members
    data, headers, pads = bytearray(uint(0o177454, 2)), [], []
    for member in all_members:
        headers.append(len(data))
        size = len(member.data)
        data += member.name.encode().ljust(14, b"\0") + bytes(8) + uint(size >> 16, 2) + uint(size & 0xffff, 2)
        data += member.data
        if size % 2:
            pads.append({"member": member.name, "offset": len(data)})
            data += b"\0"
    return bytes(data), headers, pads


def padding(audit, artifact):
    prefix = "padding/"
    report = artifact.json(prefix + "summary.json")
    require(report["status"] == "passed" and report["passed"] == 18 and report["failed"] == 0, "padding status")
    require(report["testSha256"] == record(audit.git("tests/archiver/padding.py"))["sha256"], "padding pinned checker")
    require(re.fullmatch(r"[0-9a-f]{64}", report["aalSha256"]), "recorded aal hash")
    empty, odd, one, even = Member("empty.m", b""), Member("odd.m", b"abc"), Member("one.m", b"x"), Member("even.m", b"12")
    seed = Member("seed.m", b"\xa5" * 64)
    short = [seed, empty, odd, one, even]
    boundaries = [Member("n%d.m" % size, bytes([value]) * size)
                  for size, value in [(10240, 0x91), (10239, 0x92), (10240, 0x93),
                                      (10241, 0x94), (20481, 0x95), (65537, 0x96)]]
    boundaries[2] = Member("even-block.m", boundaries[2].data)
    first, last = object_member("first.o", "firstnative"), object_member("last.o", "last")
    replacement = object_member(first.name, "replacement-long")
    indexed = [seed, first, odd, empty, last]
    cases = [
        ("create-short", "qc", short, None, False, False),
        ("create-member-list", "qcF", short, None, False, False),
        ("create-other-history", "qc", [Member(seed.name, b"\x5a" * 64), odd], None, False, False),
        ("create-empty", "qc", [empty], None, False, False),
        ("create-large-odd-alone", "qc", [Member("large.m", b"\xc3" * 10241)], None, False, False),
        ("create-boundaries", "qc", boundaries, None, False, False),
        ("append-legacy", "qc", [seed, odd, even], [seed, odd], True, False),
        ("replace-and-copy", "rc", [one, odd], [Member(one.name, seed.data), odd], True, False),
        ("delete-to-odd-final", "d", [seed, odd], [seed, odd, even], True, False),
        ("rewrite-final-padding", "d", [seed, odd], [seed, odd], False, False),
        ("rewrite-unpadded-legacy", "d", [seed, odd], [seed, odd], False, True),
        ("indexed-create", "qc", indexed, None, False, False),
        ("indexed-member-list", "qcF", indexed, None, False, False),
        ("indexed-append", "qc", indexed, indexed[:-1], True, False),
        ("indexed-replace", "rc", [seed, replacement, odd, empty, last], indexed, True, False),
        ("indexed-delete", "d", [seed, odd, empty, last], indexed, True, False),
    ]
    names = [case[0] for case in cases] + ["extract-without-padding", "print-without-padding"]
    require([row["name"] for row in report["controls"]] == names and len(report["commands"]) == 18,
            "padding complete control/command membership")
    for command in report["commands"]:
        require(command["status"] == "passed" and command["command"][0] == report["aal"], "padding command status/tool")
        artifact.streams(prefix, command)
        artifact.ref(prefix, command["archive"])
    for row, command, (name, options, members, initial, legacy, unpadded) in zip(
            report["controls"], report["commands"], cases):
        require(row["status"] == "passed" and row["options"] == options
                and command["command"][1] == options, "padding operation")
        require(command["stdout"]["path"] == name + "-" + options + ".stdout"
                and command["stderr"]["path"] == name + "-" + options + ".stderr"
                and command["archive"]["path"] == name + "-" + options + ".archive.a",
                "padding retained command paths")
        operand_overrides = {"append-legacy": [even.name], "replace-and-copy": [one.name],
                             "delete-to-odd-final": [even.name], "rewrite-final-padding": ["absent.m"],
                             "rewrite-unpadded-legacy": ["absent.m"], "indexed-append": [last.name],
                             "indexed-replace": [first.name], "indexed-delete": [first.name]}
        operands = ["members.txt"] if "F" in options else operand_overrides.get(name, [member.name for member in members])
        require(command["command"][2].endswith("/" + name + "/library.a")
                and command["command"][3:] == operands, "padding command/member binding")
        expected, headers, pads = expected_archive(members)
        actual = artifact.get(prefix + name + ".actual.a")
        normalized = bytearray(actual)
        for offset in headers:
            require(offset + 22 <= len(normalized), "padding fixture-derived header bounds")
            normalized[offset + 14:offset + 22] = bytes(8)
        require(bytes(normalized) == expected == artifact.get(prefix + name + ".expected.a")
                == artifact.get(prefix + name + ".normalized.a"), "padding independent archive bytes")
        require(artifact.ref(prefix, command["archive"]) == actual, "padding command archive/output identity")
        require(row["bytes"] == row["expectedBytes"] == len(expected)
                and row["sha256"] == record(actual)["sha256"]
                and row["normalizedSha256"] == row["expectedSha256"] == record(expected)["sha256"]
                and row["differentByteCount"] == 0 and row["firstDifferences"] == [], "padding result hashes")
        require(row["padding"] == [pad | {"actual": "00"} for pad in pads], "padding zero-byte positions")
        require(row["members"] == [{"name": member.name, **record(member.data), "symbol": member.symbol}
                                  for member in members], "padding source-derived members")
        if initial is not None:
            before, old_headers, old_pads = expected_archive(initial)
            before = bytearray(before)
            for offset in old_headers:
                before[offset + 20:offset + 22] = uint(0o644, 2)
            if legacy:
                for pad in old_pads:
                    before[pad["offset"]] = 0xa5
            if unpadded:
                require(old_pads[-1]["offset"] == len(before) - 1, "unpadded legacy fixture")
                del before[-1]
            require(artifact.get(prefix + name + ".before.a") == before, "padding exact retained legacy input")
    legacy, headers, pads = expected_archive(indexed)
    legacy = bytearray(legacy)
    for offset in headers:
        legacy[offset + 20:offset + 22] = uint(0o644, 2)
    for pad in pads:
        legacy[pad["offset"]] = 0xa5
    for row, command, option in zip(report["controls"][-2:], report["commands"][-2:], ("x", "p")):
        require(row["status"] == "passed" and command["command"][1] == option
                and artifact.ref(prefix, command["archive"]) == legacy, "legacy read preserves original bytes")
        require(command["stdout"]["path"] == "read-legacy-" + option + ".stdout"
                and command["stderr"]["path"] == "read-legacy-" + option + ".stderr"
                and command["archive"]["path"] == "read-legacy-" + option + ".archive.a"
                and command["command"][2].endswith("/read-legacy/legacy.a")
                and command["command"][3:] == ([] if option == "x" else [last.name]),
                "legacy read command binding")
    require(artifact.ref(prefix, report["commands"][-1]["stdout"]) == last.data, "print returns exact member without pad")
    return {"controls": 18, "completeArchiveByteComparisons": 16, "retainedLegacyReadSnapshots": 2,
            "exactPrintedMemberComparison": 1, "commands": 18, "aalSha256": report["aalSha256"],
            "limits": ["Extracted member files were removed with the CI temporary directory; extraction contents remain a recorded CI observation.",
                       "Legacy input/read snapshots intentionally contain nonzero or missing padding; they are not rejected output artifacts.",
                       "The staged aal executable is not retained; its digest is recorded only."]}


def algol(audit, artifact):
    prefix = "a68-source/"
    report = artifact.json(prefix + "qualification.json")
    require(report["status"] == "passed" and report["passed"] is True and report["errors"] == []
            and report["expectedMembers"] == 42 and report["timeoutSeconds"] == 30, "Algol status")
    require(report["testSha256"] == record(audit.git("scripts/test-a68-library-metadata.py"))["sha256"], "Algol pinned checker")
    exclusions = COMMON_EXCLUSIONS + [".obj/em-library-reproducibility/a68-source"]
    audit.source(report["sourceCheckout"], exclusions)
    require(report["sourceInventory"]["path"] == "source-inventory.json", "Algol inventory path")
    audit.inventory(artifact.ref(prefix, report["sourceInventory"]), report["sourceCheckout"], exclusions)
    makefile = audit.git("lang/a68s/liba68s/Makefile").decode().replace("\\\n", " ")
    names = re.search(r"^CFILES=(.*)$", makefile, re.M).group(1).split() + ["ini.c"]
    require(len(names) == len(set(names)) == 21, "pinned Algol C source set")
    expected_ids = [model + "/" + PurePosixPath(name).with_suffix(".o").name
                    for model in ("em24", "em44") for name in names]
    require([row["id"] for row in report["cells"]] == expected_ids
            and set(report["archives"]) == {"em24", "em44"}
            and set(report["tools"]) == {"aal", "em_decode"}, "Algol complete source/member membership")
    for entry in [*report["tools"].values(), *report["archives"].values()]:
        recorded_file(entry)
    commands = report["commands"]
    require(len(commands) == 86, "Algol command count")
    by_stdout = {}
    for command in commands:
        artifact.streams(prefix, command)
        require(command["stdout"]["path"] not in by_stdout, "duplicate Algol command output")
        by_stdout[command["stdout"]["path"]] = command
    for model in ("em24", "em44"):
        command = by_stdout[model + "/list.stdout"]
        require(command["argv"] == [report["tools"]["aal"]["path"], "t", report["archives"][model]["path"]],
                "Algol listing command binding")
        listing = artifact.ref(prefix, command["stdout"]).decode("ascii").splitlines()
        for name in names:
            member = PurePosixPath(name).with_suffix(".o").name
            require(listing.count(member) == 1, "Algol unique member listing")
    for row in report["cells"]:
        model, member = row["id"].split("/")
        source_path = "lang/a68s/liba68s/" + PurePosixPath(member).with_suffix(".c").name
        require(row["model"] == model and row["member"] == member and row["passed"] is True
                and row["errors"] == [] and row["expectedSource"] == {"file": source_path}, "Algol row contract")
        require(row["source"]["path"] == source_path, "Algol source path")
        audit.primitives.verify(audit.git(source_path), row["source"], source_path)
        directory = model + "/" + member + "/"
        require(row["compact"]["path"] == directory + "member.k"
                and row["decoded"]["path"] == directory + "member.e", "Algol retained member paths")
        compact, decoded = artifact.ref(prefix, row["compact"]), artifact.ref(prefix, row["decoded"])
        actual, _ = final_source(decoded)
        require(actual == row["actualSource"] and actual["file"] == source_path, "Algol actual logical filename")
        extract = by_stdout[directory + "member.k"]
        decode = by_stdout[directory + "member.e"]
        require(extract["argv"] == [report["tools"]["aal"]["path"], "p", report["archives"][model]["path"], member],
                "Algol extraction command")
        require(decode["argv"][0] == report["tools"]["em_decode"]["path"] and len(decode["argv"]) == 2
                and decode["argv"][1].endswith("/" + directory + "member.k"), "Algol decode command")
        require(artifact.ref(prefix, extract["stdout"]) == compact and artifact.ref(prefix, decode["stdout"]) == decoded,
                "Algol retained stdout/member identity")
    require(report["summary"] == {"expectedMembers": 42, "members": 42, "passed": 42, "failed": 0}, "Algol summary")
    return {"members": 42, "models": ["em24", "em44"], "commands": 86,
            "tools": report["tools"], "recordedArchives": report["archives"],
            "limits": ["Line counts are retained observations, not independently specified expected values.",
                       "Complete staged archives and tool executables are not retained; only the extracted member/decoded bytes are rehashed.",
                       "This inspects existing staged C members; it does not rebuild libraries, inspect Pascal implementation or execute target programs."]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--metadata", type=Path, required=True, help="Independently fetched complete artifact-list JSON")
    parser.add_argument("--optimizer-zip", type=Path, required=True)
    parser.add_argument("--em-zip", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    os.environ["GIT_NO_LAZY_FETCH"] = "1"
    args.output.mkdir(parents=True, exist_ok=True)
    result = {"schemaVersion": 1, "status": "failed", "errors": [],
              "workflowHead": HEAD, "workflowRun": RUN, "compiledSource": SOURCE, "compiledSourceTree": SOURCE_TREE,
              "scope": "Retained bytes and receipts for four original Intel-macOS regression groups only.",
              "limits": ["No compiler/build/test reruns or target executions.",
                         "The separate host/job audit establishes actual Intel hardware, clean initial checkout and successful complete original Mac job.",
                         "No arm64 qualification, whole-package reproducibility or complete EM-library regeneration claim."]}
    try:
        audit = Audit(args.repo.resolve())
        metadata_data = args.metadata.read_bytes()
        metadata = parse(metadata_data)
        opt = Artifact(args.optimizer_zip, metadata, "ack-em-opt-binary-macos-" + HEAD, audit.primitives)
        em = Artifact(args.em_zip, metadata, "ack-em-library-reproducibility-macos-" + HEAD, audit.primitives)
        result["artifacts"] = {"optimizer": opt.identity, "emMetadata": em.identity}
        result["optimizer"] = optimizer(audit, opt)
        result["cSourceMetadata"] = c_source(audit, em)
        result["archivePadding"] = padding(audit, em)
        result["algolMetadata"] = algol(audit, em)
        require(result["archivePadding"]["aalSha256"] == result["algolMetadata"]["tools"]["aal"]["sha256"],
                "cross-receipt aal digest")
        decoder = result["algolMetadata"]["tools"]["em_decode"]
        expected_decoder = {key: decoder[key] for key in ("path", "sha256")}
        require(result["optimizer"]["toolRoles"]["em_decode"] == expected_decoder
                == result["cSourceMetadata"]["toolRoles"]["em_decode"], "cross-receipt decoder role/path/digest")
        require(result["optimizer"]["toolRoles"]["em_encode"]
                == result["cSourceMetadata"]["toolRoles"]["em_encode"], "cross-receipt encoder role/path/digest")
        retained = {}
        for label, artifact in (("optimizer", opt), ("em", em)):
            for name, data in artifact.files.items():
                retained[label + "/" + name] = data
        bundle = args.output / "retained-regressions.tar.xz"
        with tarfile.open(bundle, "w:xz") as tar:
            for name, data in sorted(retained.items()):
                info = tarfile.TarInfo(name)
                info.size, info.mode, info.mtime = len(data), 0o644, 0
                tar.addfile(info, io.BytesIO(data))
        inventory = [{"path": name, **record(data)} for name, data in sorted(retained.items())]
        retention = {"file": bundle.name, **record(bundle.read_bytes()), "members": inventory,
                     "scope": "Every original file payload from the two verified regression artifacts; outer ZIP wrappers excluded."}
        (args.output / "retained-regressions.json").write_text(json.dumps(retention, indent=2) + "\n")
        (args.output / "artifact-metadata.json").write_bytes(metadata_data)
        for name, data in (
                ("optimizer-qualification.json", opt.get("qualification.json")),
                ("c-source-qualification.json", em.get("source/qualification.json")),
                ("padding-summary.json", em.get("padding/summary.json")),
                ("algol-qualification.json", em.get("a68-source/qualification.json"))):
            (args.output / name).write_bytes(data)
        result.update(status="passed", pinnedInputs=audit.inputs, sharedByteVerifier=audit.helper,
                      sourceInventory=audit.source_inventory, metadataFile=record(metadata_data),
                      helper=record(Path(__file__).read_bytes()),
                      retainedBundle={key: retention[key] for key in ("file", "bytes", "sha256")},
                      retainedFileCount=len(retained),
                      artifactReferenceDigestsChecked=opt.references + em.references,
                      uniqueReferencedFiles=len(opt.referenced_paths) + len(em.referenced_paths))
    except Exception as error:
        result["errors"].append(str(error))
    (args.output / "audit.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({key: result.get(key) for key in ("status", "errors", "sourceInventory", "retainedBundle",
                                                     "retainedFileCount", "artifactReferenceDigestsChecked")}, indent=2))
    return 0 if result["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
