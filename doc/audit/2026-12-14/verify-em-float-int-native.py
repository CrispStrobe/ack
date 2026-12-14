#!/usr/bin/env python3
"""Independently verify original CFI/CFU native evidence and shared reports.

verify_report(report, read, baseline=False) checks a report and its original
fixture bytes without importing the test generator. IEEE finite input is
independently decoded by Python struct/as_integer_ratio into unbounded exact
integers; an explicit acceptance inventory derives every trap/stack contract.
The CLI additionally binds original ZIPs, exact source trees and actual host
width/ELF probes. Native interpreter cores are never retained.
"""
import argparse
import gzip
import hashlib
from functools import lru_cache
from itertools import product
from collections import Counter
from fractions import Fraction
import json
from pathlib import Path
import re
import subprocess
import struct
import sys
import tempfile
import zipfile


def sha(data):
    return hashlib.sha256(data).hexdigest()


def digest(items):
    return sha(json.dumps(items, sort_keys=True, separators=(",", ":")).encode())


def require(test, what):
    if not test:
        raise ValueError(what)


def git(*args):
    return subprocess.check_output(["git", *args])


def tree(commit):
    return git("rev-parse", "--verify", commit + "^{tree}").decode().strip()


@lru_cache(maxsize=8)
def inventory(commit):
    entries = []
    for line in git("ls-tree", "-r", "-z", commit).split(b"\0"):
        if not line:
            continue
        raw, name = line.split(b"\t", 1)
        mode, typ, blob = raw.split()
        require(typ == b"blob", name)
        entries.append((name.decode(), mode, blob))
    # Inventory modes use stat.S_IMODE semantics, including symlink lstat.
    files = []
    ordered = sorted(entries)
    with tempfile.TemporaryFile() as batch:
        batch.write(b"".join(blob + b"\n" for _, _, blob in ordered))
        batch.seek(0)
        with subprocess.Popen(["git", "cat-file", "--batch"], stdin=batch,
                              stdout=subprocess.PIPE) as proc:
            for name, mode, blob in ordered:
                actual, kind, size = proc.stdout.readline().split()
                require(actual == blob and kind == b"blob", name)
                data = proc.stdout.read(int(size))
                require(proc.stdout.read(1) == b"\n", name)
                if mode == b"120000":
                    files.append(dict(path=name, type="symlink", target=data.decode(), mode=0o777))
                else:
                    files.append(dict(path=name, type="file", mode=int(mode, 8) & 0o777,
                                      bytes=len(data), sha256=sha(data)))
    require(proc.returncode == 0, "Git inventory")
    return digest(files), len(files)


MODELS = {"em22": (2, 2), "em24": (2, 4), "em44": (4, 4)}
ROUTES = ("plain", "em_opt", "em_opt2")
OPERATIONS = ("cfi", "cfu")
FRA_WARNING = "Returned function result may be garbled"
FLOAT_WARNING = "Local float expected"
EXCLUDED = [".obj", ".ninja_log", "compile_commands.json", "bdos.img"]


@lru_cache(maxsize=16384)
def decode(pattern, width):
    """Use a different decoding path from the test's IEEE integer shifts.

    Binary32 -> Python binary64 widening is exact. as_integer_ratio() and
    Python int have unbounded result widths, including the largest finite
    binary64 input. Nonfinite bit patterns are classified before unpacking.
    """
    require(width in (4, 8) and 0 <= pattern < 1 << (width * 8), "IEEE input width")
    fraction_bits, exponent_bits = (23, 8) if width == 4 else (52, 11)
    sign = bool(pattern >> (width * 8 - 1))
    exponent = (pattern >> fraction_bits) % (1 << exponent_bits)
    fraction = pattern % (1 << fraction_bits)
    if exponent == (1 << exponent_bits) - 1:
        return ("nan" if fraction else "infinity"), sign, None, None
    value = struct.unpack("<f" if width == 4 else "<d", pattern.to_bytes(width, "little"))[0]
    numerator, denominator = value.as_integer_ratio()
    truncated = int(value)
    quotient = abs(numerator) // denominator
    require(truncated == (-quotient if numerator < 0 else quotient), "independent truncations disagree")
    category = "normal" if exponent else "subnormal" if fraction else "zero"
    return category, sign, Fraction(numerator, denominator), truncated


def validate_oracle(record, anchor=False):
    operation, src, dst = record["operation"], record["sourceSize"], record["destSize"]
    require(operation in OPERATIONS and src in (4, 8) and dst in (2, 4, 8), "oracle profile")
    source, expected = (bytes.fromhex(record[k]) for k in ("operandHex", "expectedHex"))
    require(len(source) == src and len(expected) == dst, "oracle byte widths")
    bits = int.from_bytes(source, "little")
    category, negative, value, truncated = decode(bits, src)
    modulus, limit = 1 << (dst * 8), 1 << (dst * 8 - 1)
    result = 0 if truncated is None else truncated % modulus
    error = operation == "cfi" and (truncated is None or not -limit <= truncated < limit)
    require(expected == result.to_bytes(dst, "little") and type(record["conversionError"]) is bool
            and record["conversionError"] == error, "wrong conversion result/range policy")
    keys = {"operation", "sourceSize", "destSize", "operandHex", "expectedHex", "conversionError"}
    if not anchor:
        keys |= {"category", "negative", "truncated"}
        require(record["category"] == category and type(record["negative"]) is bool
                and record["negative"] == negative
                and record["truncated"] == (None if truncated is None else str(truncated)),
                "wrong classification/truncated integer")
        if value is not None:
            keys |= {"exactNumerator", "exactDenominator"}
            require(record["exactNumerator"] == str(value.numerator)
                    and record["exactDenominator"] == str(value.denominator), "wrong exact rational")
    require(set(record) == keys, "unexpected oracle fields")
    return bits


def named(items, description):
    require(isinstance(items, list), description + " is not a list")
    result = {item["name"]: item for item in items}
    require(len(items) == len(result), "duplicate " + description)
    return result


def safe_name(name):
    require(isinstance(name, str) and name and "\\" not in name and not name.startswith("/")
            and all(part not in ("", ".", "..") for part in name.rstrip("/").split("/")),
            "unsafe retained path")
    return name


def candidate_records(report):
    return {key: report[key] for key in ("fixtures", "runtimeCases", "oracles", "oracleAnchors")}


def expected_cases():
    """Independent acceptance inventory; neither generator nor C is imported."""
    result = {}
    for model, (word, _) in MODELS.items():
        widths = (2, 4, 8) if word == 2 else (4, 8)
        def add(label, routes=ROUTES, status=0, diagnostic=None, mask=0, checked=True,
                stack=None, core_stack=None, fra_size=0, instructions=None,
                baseline=None, baseline_stack=None, **extra):
            for route in routes:
                name = f"{model}-{label}-{route}"
                contract = dict(extra)
                if stack is not None:
                    contract["expectStackBytes"] = stack
                if fra_size:
                    contract.update(expectFraDefined=False, expectFraSize=fra_size)
                if diagnostic:
                    contract["expectStderrIncludes"] = diagnostic
                spec = dict(model=model, label=label, route=route, status=status,
                            diagnostic=diagnostic, mask=mask, checked=checked,
                            contract=contract, instructions=instructions,
                            baseline=baseline, baseline_stack=baseline_stack)
                if diagnostic:
                    spec["core"] = dict(expectIgnoreMask=mask, expectFraDefined=False,
                                        expectFraSize=fra_size,
                                        expectStackBytes=stack if stack is not None else core_stack)
                result[name] = spec

        for operation, src, dst, mode in product(OPERATIONS, (4, 8), widths,
                                               ("checked", "masked", "unchecked")):
            add(f"{operation}-{src}-to-{dst}-{mode}", checked=mode != "unchecked",
                mask=1024 if mode == "masked" else 0)
        for operation, src, dst in product(OPERATIONS, (4, 8), widths):
            add(f"legacy-{operation}-{src}-to-{dst}",
                baseline=(1, "Illegal instruction") if dst == 8 else (0, None),
                baseline_stack=src + word if dst == 8 else None)
            add(f"transport-{operation}-{src}-to-{dst}")
        for src in ((4, 8) if word == 2 else (8,)):
            add(f"pretruncation-{src}", baseline=(1, "Conversion error"), baseline_stack=word)
        for operation, src, dst, bit, mask in (("cfi", 8, 8, 63, 0),
                                               ("cfi", 8, word, 0, 1024),
                                               ("cfu", 8, 8, 0, 0),
                                               ("cfu", 4, 8, 0, 0)):
            add(f"wrong-byte-{operation}-{src}-to-{dst}-{bit}", status=41, mask=mask)
        add("wrong-stack", routes=("plain",), status=41)
        for operation in OPERATIONS:
            add(f"handler-{operation}")
            add(f"wrong-handler-{operation}", routes=("plain",), status=42)
        add("fra-control", expectFraWarning=False)
        for operation, (src, dst) in product(OPERATIONS, ((4, 8), (8, word))):
            add(f"fra-{operation}-{src}-to-{dst}", expectFraWarning=True)
        for operation in OPERATIONS:
            add(f"fra-invalid-{operation}", status=1, diagnostic="Illegal instruction",
                fra_size=8, stack=4 + word)
        add("fra-conversion", status=1, diagnostic="Conversion error", fra_size=8, stack=word)
        for operation, src, raw in product(OPERATIONS, (4, 8), (False, True)):
            add(f"shadow-{operation}-{src}-raw-{raw}", expectFloatWarning=raw)
        for dst, label in product((word, 8), ("upper", "lower", "infinity", "signalling-nan")):
            add(f"uncaught-{dst}-{label}", status=1, diagnostic="Conversion error", stack=word,
                instructions=["cfi"])
        for first, diagnostic, mask in (("arithmetic", "Integer overflow", 0),
                                         ("width", "Illegal instruction", 0),
                                         ("conversion", "Conversion error", 0),
                                         ("cfu-explicit", "Conversion error", 0),
                                         ("masked-explicit", "Integer overflow", 1024)):
            add("first-" + first, status=1, diagnostic=diagnostic, mask=mask, core_stack=0,
                stack=None if first == "arithmetic" else 16 if first == "width" else word)
        sign = 1 << (word * 8 - 1)
        invalid = [(3, 14), (7, 14), (0, 44), (-1, 54), (0, 4), (4, 0), (1, 4), (4, 1),
                   (2, 4), (4, 16), (16, 4), (8, 16), (4, -1), (-sign, -sign), (sign - 1, sign - 1)]
        if word == 4:
            invalid += [(4, 2), (8, 2)]
        for operation in OPERATIONS:
            for src, dst in invalid:
                add(f"invalid-{operation}-{src}-to-{dst}", status=1, diagnostic="Illegal instruction",
                    stack=16, baseline=(0, None) if (src, dst) == (3, 14) else None)
            for (src, dst), mode in product(((3, 14), (4, 16)), ("masked", "unchecked")):
                add(f"invalid-{operation}-{src}-to-{dst}-{mode}", status=1,
                    diagnostic="Illegal instruction", stack=16, instructions=[operation],
                    checked=mode != "unchecked", mask=1024 if mode == "masked" else 0)
            add(f"invalid-before-operand-{operation}", status=1, diagnostic="Illegal instruction",
                stack=0, instructions=[operation])
    require(len(result) == 1191, "acceptance inventory count")
    require(sum(s["baseline"] is not None for s in result.values()) == 129, "predecessor inventory count")
    return result


def verify_oracles(report, sources):
    oracles = report["oracles"]
    expected_labels, cohorts, rows = set(), {}, 0
    def profile(label, operation, src, dst, count, cohort=False, pretruncation=False):
        nonlocal rows
        expected_labels.add(label)
        records = oracles[label]
        require(len(records) == count, label + ": operand count")
        values = []
        for record in records:
            require(record["operation"] == operation and record["sourceSize"] == src
                    and record["destSize"] == dst, label + ": oracle profile mismatch")
            values.append(validate_oracle(record))
        require(len(values) == len(set(values)), label + ": duplicate operands")
        if cohort:
            require(cohorts.setdefault(src, set(values)) == set(values), label + ": source cohorts differ")
            p, e, bias = (23, 8, 127) if src == 4 else (52, 11, 1023)
            infinity = ((1 << e) - 1) << p
            needed = {0, 1, (1 << p) - 1, 1 << p, infinity - 1,
                      infinity, infinity | 1, infinity | (1 << (p - 1))}
            for exponent in (15, 16, 31, 32, 63, 64, 65, 100):
                center = (exponent + bias) << p
                needed.update((center - 1, center, center + 1))
            needed |= {bits | (1 << (src * 8 - 1)) for bits in needed}
            require(needed <= set(values), label + ": missing boundary/nonfinite inputs")
        if pretruncation:
            require(decode(values[0], src)[2] == Fraction((1 << (dst * 8)) - 1, 2),
                    label + ": wrong predecessor boundary")
        if "-legacy-" in label:
            for bits in values:
                _, _, value, truncated = decode(bits, src)
                require(value is not None and (-2147483648 <= truncated <= 2147483647
                        if operation == "cfi" else 0 <= truncated <= 4294967295),
                        label + ": predecessor would depend on an out-of-range host cast")
        for route in ROUTES:
            name, source = label + "-" + route, sources[label + "-" + route]
            require(source.count(" " + operation + "\n") == 2 * len(records), name + ": conversion count")
            require(f"srcsize\n con {src}\ndstsize\n con {dst}\n" in source,
                    name + ": runtime-width declarations")
            for index, record in enumerate(records):
                for key, prefix in (("operandHex", "a"), ("expectedHex", "e")):
                    encoded = ",".join(f"{byte}U1" for byte in bytes.fromhex(record[key]))
                    require(source.count(f"\n{prefix}{index}\n rom {encoded}\n") == 1,
                            name + ": oracle not bound to source bytes")
        rows += len(records)

    for model, (word, _) in MODELS.items():
        widths = (2, 4, 8) if word == 2 else (4, 8)
        for operation, src, dst in product(OPERATIONS, (4, 8), widths):
            for mode in ("checked", "masked", "unchecked"):
                profile(f"{model}-{operation}-{src}-to-{dst}-{mode}", operation, src, dst,
                        178 if src == 4 else 208, cohort=True)
            profile(f"{model}-legacy-{operation}-{src}-to-{dst}", operation, src, dst,
                    6 if operation == "cfi" else 4)
        for src in ((4, 8) if word == 2 else (8,)):
            profile(f"{model}-pretruncation-{src}", "cfi", src, word, 1, pretruncation=True)
    require(set(oracles) == expected_labels and len(oracles) == 133 and rows == 18693,
            "oracle profile coverage")
    anchors = report["oracleAnchors"]
    identities = [(r["operation"], r["sourceSize"], r["destSize"], r["operandHex"]) for r in anchors]
    known = [(0x80000000, 4, 8), (0x00000001, 4, 2), (0x80000001, 4, 2),
             (0x3FE00000, 4, 2), (0xBFE00000, 4, 2), (0xBF400000, 4, 8),
             (0x46FFFF00, 4, 2), (0xC7000080, 4, 2), (0x47000000, 4, 2),
             (0xC7000100, 4, 2), (0x41DFFFFFFFE00000, 8, 4),
             (0x43DFFFFFFFFFFFFF, 8, 8), (0x43E0000000000000, 8, 8),
             (0xC3E0000000000000, 8, 8), (0xC3E0000000000001, 8, 8),
             (0x43EFFFFFFFFFFFFF, 8, 8), (0x43F0000000000000, 8, 8),
             (0xC3F0000000000001, 8, 8), (0x7F7FFFFF, 4, 8),
             (0x7FEFFFFFFFFFFFFF, 8, 8), (0x7F800000, 4, 8), (0xFF800000, 4, 4),
             (0x7F800001, 4, 4), (0x7FC00001, 4, 4),
             (0x7FF0000000000001, 8, 8), (0xFFF8000000000001, 8, 8)]
    expected = {(op, src, dst, bits.to_bytes(src, "little").hex())
                for op, (bits, src, dst) in product(OPERATIONS, known)}
    require(len(identities) == 52 and len(set(identities)) == 52 and set(identities) == expected,
            "literal anchor inventory mismatch")
    for anchor in anchors:
        validate_oracle(anchor, anchor=True)
    return dict(oracleProfiles=len(oracles), oracleRows=rows, oracleAnchors=len(anchors),
                uniqueBinary32Operands=len(cohorts[4]), uniqueBinary64Operands=len(cohorts[8]))


def check_observation(check, status, diagnostic, observed, label):
    require(check["pass"] is True and check["status"] == status and check["stdoutHex"] == ""
            and check["observed"] == observed, label + ": observed status/registers/warnings")
    if diagnostic:
        require('trap "' + diagnostic + '" not caught' in check["stderr"], label + ": fatal diagnostic")
    else:
        require(check["stderr"] == "", label + ": unexpected stderr")
    for key, warning in (("expectFraWarning", FRA_WARNING), ("expectFloatWarning", FLOAT_WARNING)):
        if key in observed:
            require((warning in check["messages"]) == observed[key], label + ": warning receipt")
    if diagnostic == "Illegal instruction":
        require(FLOAT_WARNING not in check["messages"], label + ": malformed width read a float")


def verify_report(report, read_file, baseline=False):
    """Verify all candidate bytes and contracts; caller binds source/package."""
    require(report["schemaVersion"] == 1 and report["status"] == "passed"
            and report["sourceCheckout"] == report["sourceAtEnd"], "unstable/failed qualification")
    source = report["sourceCheckout"]
    require(source["repository"] == "https://github.com/CrispStrobe/ack"
            and re.fullmatch("[0-9a-f]{40}", source["revision"])
            and re.fullmatch("[0-9a-f]{64}", source["sha256"])
            and source["excludedPaths"] == EXCLUDED, "invalid source identity")
    require(len(report["tools"]) == (7 if baseline else 6)
            and all(re.fullmatch("[0-9a-f]{64}", value) for value in report["tools"].values()),
            "tool fingerprints")
    require(Counter(Path(path).name for path in report["tools"]) == dict(
        em_encode=1, em_decode=1, em_ass=1, em_opt=1, em_opt2=1, em_int=2 if baseline else 1),
        "tool profile mismatch")
    fixtures = named(report["fixtures"], "fixtures")
    cases = named(report["runtimeCases"], "runtime contracts")
    checks = named(report["checks"], "checks")
    specs = expected_cases()
    previous = {name + "-baseline": spec for name, spec in specs.items()
                if spec["baseline"] is not None} if baseline else {}
    require(set(fixtures) == set(specs) == set(cases), "incomplete candidate coverage")
    require(set(checks) == set(specs) | set(previous), "incomplete predecessor coverage")
    require(len(fixtures) == 1191 and len(checks) == (1320 if baseline else 1191),
            "qualification count mismatch")
    sources, encoded_inputs, encoded_by_source = {}, {}, {}
    for name, item in fixtures.items():
        spec = specs[name]
        route, model = spec["route"], spec["model"]
        require(item["route"] == route and item["checked"] is spec["checked"],
                name + ": wrong route/TEST mode")
        for key, suffix in (("source", ".e"), ("compact", ".k" if route == "plain" else ".m"),
                            ("image", ".out")):
            require(item[key] == name + suffix
                    and sha(read_file(safe_name(item[key]))) == item[key + "Sha256"],
                    name + ": wrong " + key + " bytes")
        image = read_file(item["image"])
        require(len(image) >= 16 and image[:2] == b"\xad\x0e"
                and image[8:12] == bytes((int(model[2]), 0, int(model[3]), 0)),
                name + ": linked image model")
        require(bool(int.from_bytes(image[2:4], "little") & 1) is spec["checked"],
                name + ": linked image TEST bit")
        text = read_file(item["source"]).decode()
        require(text.startswith(f" mes 2,{MODELS[model][0]},{MODELS[model][1]}\n"),
                name + ": readable source model")
        sources[name] = text
        encoded_hash = sha(read_file(safe_name(name + ".k")))
        require(encoded_by_source.setdefault(item["sourceSha256"], encoded_hash) == encoded_hash,
                name + ": identical source encoded differently")
        encoded_inputs[name] = encoded_hash
        if spec["instructions"] is not None and route != "plain":
            require(item["conversionInstructions"] == spec["instructions"],
                    name + ": decoded conversion instructions")
        else:
            require("conversionInstructions" not in item, name + ": unexpected decoded receipt")
        expected = dict(name=name, model=model, image=item["image"], imageSha256=item["imageSha256"],
                        expectStatus=spec["status"], expectStdoutHex="",
                        expectStderrEmpty=spec["diagnostic"] is None, expectIgnoreMask=spec["mask"],
                        **spec["contract"])
        require(cases[name] == expected, name + ": runtime contract differs from acceptance inventory")
        observed = spec.get("core", {key: value for key, value in spec["contract"].items()
                                    if key in ("expectFraWarning", "expectFloatWarning")})
        check_observation(checks[name], spec["status"], spec["diagnostic"], observed, name)
        if name + "-baseline" in previous:
            status, diagnostic = spec["baseline"]
            old_observed = dict(expectIgnoreMask=0, expectFraDefined=False, expectFraSize=0,
                                expectStackBytes=spec["baseline_stack"]) if diagnostic else {}
            check_observation(checks[name + "-baseline"], status, diagnostic, old_observed,
                              name + "-baseline")
    oracle_summary = verify_oracles(report, sources)
    candidates = candidate_records(report)
    return dict(status="passed", checks=len(checks), fixtures=len(fixtures), runtimeContracts=len(cases),
                candidateFixtures=1191, predecessorChecks=len(previous),
                predecessorInterpreterChecks=len(previous), predecessorOptimizerChecks=0,
                verifiedFixtureFiles=3 * len(fixtures) + sum(f["route"] != "plain" for f in fixtures.values()),
                candidateEncodedInputsSha256=digest(encoded_inputs), **oracle_summary,
                fixtureModels=Counter(c["model"] for c in cases.values()),
                fixtureRoutes=Counter(f["route"] for f in fixtures.values()),
                explicitIgnoreMaskContracts=Counter(c["expectIgnoreMask"] for c in cases.values()),
                fatalIgnoreMaskContracts=Counter(c["expectIgnoreMask"] for c in cases.values()
                                                if "expectStderrIncludes" in c),
                fatalCoreRegisterObservations=sum("expectStderrIncludes" in c for c in cases.values()),
                fraWarningsChecked=sum("expectFraWarning" in c for c in cases.values()),
                floatWarningsChecked=sum("expectFloatWarning" in c for c in cases.values()),
                fraTrapRegistersChecked=sum("expectFraDefined" in c for c in cases.values()),
                trapStackSizesChecked=sum("expectStackBytes" in c for c in cases.values()),
                candidateFixturesSha256=digest(candidates["fixtures"]),
                runtimeContractsSha256=digest(candidates["runtimeCases"]),
                oraclesSha256=digest(candidates["oracles"]),
                oracleAnchorsSha256=digest(candidates["oracleAnchors"]))


def compare_reports(reports):
    require(len(reports) >= 2, "comparison requires at least two reports")
    reference = candidate_records(reports[0])
    source = reports[0]["sourceCheckout"]["sha256"]
    for report in reports[1:]:
        require(report["sourceCheckout"]["sha256"] == source, "candidate source inventories differ")
        current = candidate_records(report)
        for field in reference:
            require(current[field] == reference[field], "candidate profiles disagree on " + field)
    return dict(identicalCandidateFixtures=len(reference["fixtures"]),
                identicalRuntimeContracts=len(reference["runtimeCases"]),
                candidateFixturesSha256=digest(reference["fixtures"]),
                runtimeContractsSha256=digest(reference["runtimeCases"]),
                oraclesSha256=digest(reference["oracles"]),
                oracleAnchorsSha256=digest(reference["oracleAnchors"]))




def verify_zip(path, artifact, checkout, source_hash, bits, retain=None):
    data = path.read_bytes()
    require("sha256:" + sha(data) == artifact["digest"] and len(data) == artifact["size_in_bytes"],
            "original ZIP digest/length mismatch")
    require(artifact["name"] == f"ack-em64-long-{bits}-{checkout}", "wrong native artifact name")
    with zipfile.ZipFile(path) as archive:
        entries = archive.namelist()
        require(len(entries) == len(set(entries)), "duplicate ZIP paths")
        require(len(entries) <= 100000 and sum(i.file_size for i in archive.infolist()) <= 1024**3
                and all(i.file_size <= 64 * 1024**2 for i in archive.infolist()), "artifact bounds")
        for name in entries:
            safe_name(name)
        prefix = "em-float-int/"
        selected = [name for name in entries if name.startswith(prefix)]
        require(selected and not any(name.endswith("/int.core") for name in selected),
                "missing CFI/CFU evidence or unexpected core")
        parser_bytes = archive.read("em64-parser/qualification.json")
        parser = json.loads(parser_bytes)
        require(parser["pass"] is True and parser["hostWidthMatches"] is True
                and parser["hostLongBits"] == bits and all(case["pass"] for case in parser["cases"]),
                "actual host-width probe failed")
        require(parser["sourceSha256"] == sha(git("show", checkout + ":util/ass/assci.c"))
                and parser["harnessSha256"] == sha(archive.read("em64-parser/initializer-parser.c")),
                "host probe source mismatch")
        binary = archive.read("em64-parser/initializer-parser")
        require(binary[:5] == b"\x7fELF" + bytes([bits // 32]), "host probe ELF class mismatch")
        require(binary[5] == 1 and int.from_bytes(binary[18:20], "little") == (3 if bits == 32 else 62),
                "host probe ELF machine mismatch")
        require(("-m32" in parser["build"]["command"]) == (bits == 32)
                and parser["build"]["status"] == 0, "host probe compiler ABI mismatch")

        def read(name):
            return archive.read(prefix + safe_name(name))

        report_bytes = read("qualification.json")
        report = json.loads(report_bytes)
        source = report["sourceCheckout"]
        require(source["revision"] == checkout and source["sha256"] == source_hash
                and source["dirty"] is False and not source["changedPaths"], "native source mismatch")
        prior_bytes = archive.read("em64-unsigned/qualification.json")
        prior = json.loads(prior_bytes)
        baseline_source = prior["baselineSource"]
        require(prior["status"] == "passed" and prior["sourceCheckout"] == source and prior["sourceAtEnd"] == source
                and baseline_source["revision"] == "55b684ba37ca87bd9177c588c2a19c7ab48295f1"
                and baseline_source["dirty"] is False and not baseline_source["changedPaths"],
                "native predecessor source mismatch")
        previous_source_hash, previous_source_files = inventory(baseline_source["revision"])
        require(baseline_source["repository"] == source["repository"]
                and baseline_source["excludedPaths"] == EXCLUDED
                and baseline_source["sha256"] == previous_source_hash, "predecessor full source inventory")
        previous = {key: value for key, value in report["tools"].items()
                    if key.endswith("/em64-arithmetic-baseline-source/.obj/staging/lib/ack/em_int")}
        require(len(previous) == 1 and all(prior["tools"].get(key) == value
                                          for key, value in report["tools"].items()),
                "native tool hashes disagree with independent source-bound suite")
        summary = verify_report(report, read, baseline=True)
        members = []
        retained_names = selected + ["em64-parser/qualification.json",
                                    "em64-parser/initializer-parser.c", "em64-parser/initializer-parser",
                                    "em64-unsigned/qualification.json"]
        for name in sorted(retained_names):
            item = archive.getinfo(name)
            require(not item.is_dir() and (item.external_attr >> 16) & 0o170000 != 0o120000,
                    "nonregular retained native member")
            payload = archive.read(name)
            members.append(dict(path=name, bytes=len(payload), sha256=sha(payload)))
            if retain is not None:
                destination = retain / name
                destination.parent.mkdir(parents=True, exist_ok=True)
                destination.write_bytes(payload)
        summary.update(reportSha256=sha(report_bytes), actualHostLongBits=bits,
                       parserReportSha256=sha(parser_bytes), parserElfClass=binary[4],
                       parserElfMachine=int.from_bytes(binary[18:20], "little"),
                       parserExecutableSha256=sha(binary),
                       predecessorSource=baseline_source, predecessorReportSha256=sha(prior_bytes),
                       predecessorTree=tree(baseline_source["revision"]),
                       predecessorSourceFiles=previous_source_files,
                       predecessorFullSourceInventoryVerified=True,
                       predecessorInterpreterSha256=next(iter(previous.values())),
                       interpreterAssemblerElfBytesRetained=False,
                       interpreterAssemblerElfClassEvidence="Successful explicit ELF-class assertions in the source-bound build workflow step",
                       toolSha256=report["tools"], artifactId=artifact["id"], artifactName=artifact["name"],
                       originalZipBytes=len(data), originalZipSha256=sha(data),
                       originalMembers=len(entries), retainedMembers=members,
                       retainedInventorySha256=digest(members))
    return summary, report




def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("artifacts", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--retain", type=Path,
                        help="fresh destination for original CFI/CFU/probe members, excluding raw cores")
    args = parser.parse_args()
    folder = args.artifacts.resolve()
    metadata_bytes = (folder / "metadata.json").read_bytes()
    metadata = json.loads(metadata_bytes)
    head, checkout = metadata["head"], metadata["checkout"]
    qualified_tree = tree(head)
    require(tree(checkout) == qualified_tree, "reviewed and CI checkout trees differ")
    if checkout != head:
        require("parent " + head in git("cat-file", "commit", checkout).decode().splitlines(),
                "CI synthetic merge does not contain reviewed head")
    run = metadata["run"]
    require(run["id"] == metadata["runId"] and run["head_sha"] == head
            and run["head_commit"]["tree_id"] == qualified_tree
            and run["status"] == "completed" and run["conclusion"] == "success"
            and run["path"] == ".github/workflows/em64-values.yml", "native run mismatch")
    source_hash, source_files = inventory(head)
    if args.retain:
        args.retain.mkdir(parents=True, exist_ok=False)
        (args.retain / "metadata.json").write_bytes(metadata_bytes)
    receipt = dict(schemaVersion=1, status="passed", repository="CrispStrobe/ack",
                   head=head, tree=qualified_tree, checkout=checkout, runId=metadata["runId"],
                   sourceInventorySha256=source_hash, sourceFiles=source_files,
                   metadataSha256=sha(metadata_bytes), profiles={})
    reports = []
    for bits in (32, 64):
        profile = metadata["profiles"][str(bits)]
        job, artifact = profile["job"], profile["artifact"]
        require(job["name"] == f"native-long-{bits}" and job["status"] == "completed"
                and job["conclusion"] == "success" and job["run_id"] == metadata["runId"]
                and all(step["conclusion"] == "success" for step in job["steps"])
                and any(step["name"] == "Check CFI and CFU truncation, range policy and exact integer bytes"
                        for step in job["steps"]), "native CFI/CFU job mismatch")
        require(artifact["workflow_run"]["id"] == metadata["runId"]
                and artifact["workflow_run"]["head_sha"] == head, "artifact source/run mismatch")
        destination = args.retain / str(bits) if args.retain else None
        summary, report = verify_zip(folder / f"{bits}.zip", artifact, checkout, source_hash, bits,
                                     retain=destination)
        members = summary.pop("retainedMembers")
        summary["retainedMemberCount"] = len(members)
        if args.retain:
            manifest = json.dumps(members, indent=2).encode() + b"\n"
            manifest_name = f"{bits}-members.json.gz"
            compressed = gzip.compress(manifest, mtime=0)
            (args.retain / manifest_name).write_bytes(compressed)
            summary.update(retainedManifest=manifest_name, retainedManifestSha256=sha(compressed))
        summary["jobId"] = job["id"]
        receipt["profiles"][str(bits)] = summary
        reports.append(report)
    receipt.update(compare_reports(reports))
    require(receipt["profiles"]["32"]["candidateEncodedInputsSha256"]
            == receipt["profiles"]["64"]["candidateEncodedInputsSha256"],
            "native encoded input dictionaries differ")
    receipt["scope"] = (
        "Original ZIP digest/length, source Git tree/inventory, actual host ABI probe/ELF class, "
        "all retained source/compact/image bytes, independent IEEE rational decoding, truncation, modulo "
        "and range-policy checks, explicit masks/FRA/float warnings and numeric core registers, "
        "predecessor interpreter observations, and identical candidate dictionaries. "
        "Tool hashes are original job observations; native raw core bodies are absent by design. "
        "The installed SDK and public Node/browser replay require their own audit.")
    output = args.output or folder / "em-float-int-native.json"
    output.write_text(json.dumps(receipt, indent=2) + "\n")
    if args.retain:
        (args.retain / "em-float-int-native.json").write_bytes(output.read_bytes())
    print(json.dumps({key: receipt[key] for key in
                      ("status", "head", "tree", "runId", "identicalCandidateFixtures",
                       "identicalRuntimeContracts", "candidateFixturesSha256",
                       "runtimeContractsSha256")}, indent=2))


if __name__ == "__main__":
    main()
