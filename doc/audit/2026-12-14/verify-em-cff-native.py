#!/usr/bin/env python3
"""Offline validator for the CFF native jobs.

Run in a Git checkout containing both original PR revisions. The argument is
a directory with metadata.json (run, job and artifact data) and 32.zip, 64.zip.
The tool reads only relevant artifact members and writes no raw core bytes.
The shared verify_report(report, read, baseline=False) API also validates
no-predecessor reports from the full push build or an installed SDK replay.
Its caller binds source and tool provenance. Candidate digests omit the 66
historical optimizer fixtures, so all 816 current fixtures compare directly.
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
FORMATS = {4: (23, 8, 127), 8: (52, 11, 1023)}
FRA_WARNING = "Returned function result may be garbled"
FLOAT_WARNING = "Local float expected"
EXCLUDED = [".obj", ".ninja_log", "compile_commands.json", "bdos.img"]


def pow2(exponent):
    return Fraction(1 << exponent) if exponent >= 0 else Fraction(1, 1 << -exponent)


@lru_cache(maxsize=16384)
def decode(pattern, width):
    fraction_bits, exponent_bits, bias = FORMATS[width]
    exponent, payload = divmod(pattern, 1 << fraction_bits)
    require(0 <= exponent < (1 << exponent_bits), "invalid unsigned IEEE encoding")
    if exponent == (1 << exponent_bits) - 1:
        return ("nan" if payload else "infinity"), payload, None
    if exponent == 0:
        return ("subnormal" if payload else "zero"), payload, payload * pow2(1 - bias - fraction_bits)
    return "normal", payload, ((1 << fraction_bits) + payload) * pow2(exponent - bias - fraction_bits)


def validate_result(operand, src, answer, dst):
    """Check exact distances to neighboring values, independently of CFF shifts."""
    require(src in FORMATS and dst in FORMATS, "unknown IEEE width")
    source_sign, source = divmod(operand, 1 << (8 * src - 1))
    result_sign, result = divmod(answer, 1 << (8 * dst - 1))
    require(source_sign in (0, 1) and result_sign == source_sign, "IEEE sign changed")
    category, payload, value = decode(source, src)
    fraction, exponent_bits, bias = FORMATS[dst]
    if src == dst:
        require(answer == operand, "identity CFF changed representation")
        return category, bool(source_sign), value
    result_category, result_payload, result_value = decode(result, dst)
    if category in ("nan", "infinity"):
        require(result_category == category, "nonfinite class changed")
        if category == "nan":
            shift = fraction - FORMATS[src][0]
            expected = (payload << shift if shift > 0 else payload >> -shift)
            expected |= 1 << (fraction - 1)
            require(result_payload == expected, "NaN payload or quiet-bit mismatch")
    else:
        maximum_pattern = (((1 << exponent_bits) - 1) << fraction) - 1
        maximum = decode(maximum_pattern, dst)[2]
        next_power = pow2(bias + 1)
        overflow_midpoint = (maximum + next_power) / 2
        if result_category == "infinity":
            require(value >= overflow_midpoint, "premature overflow")
        else:
            require(result_category != "nan" and value < overflow_midpoint, "incorrect finite result")
            distance = abs(value - result_value)
            neighbors = []
            if result:
                neighbors.append(decode(result - 1, dst)[2])
            neighbors.append(next_power if result == maximum_pattern else decode(result + 1, dst)[2])
            other = min(abs(value - neighbor) for neighbor in neighbors)
            require(distance < other or (distance == other and result % 2 == 0),
                    "not nearest/even among adjacent representable values")
    return category, bool(source_sign), value


def validate_oracle(record):
    src, dst = record["sourceSize"], record["destSize"]
    operand_bytes, result_bytes = (bytes.fromhex(record[k]) for k in ("operandHex", "expectedHex"))
    require(len(operand_bytes) == src and len(result_bytes) == dst, "oracle byte width mismatch")
    operand, answer = (int.from_bytes(b, "little") for b in (operand_bytes, result_bytes))
    category, negative, value = validate_result(operand, src, answer, dst)
    require(record["category"] == category and type(record["negative"]) is bool
            and record["negative"] == negative, "oracle class mismatch")
    keys = {"sourceSize", "destSize", "operandHex", "expectedHex", "category", "negative"}
    if value is not None:
        keys |= {"exactNumerator", "exactDenominator"}
        require(record["exactNumerator"] == str(-value.numerator if negative else value.numerator)
                and record["exactDenominator"] == str(value.denominator), "incorrect rational")
    if src != dst and value is not None:
        keys |= {"quantumPower", "roundedSignificand", "tie"}
        fraction, _, bias = FORMATS[dst]
        exponent = value.numerator.bit_length() - value.denominator.bit_length() if value else 1 - bias
        if value and value < pow2(exponent):
            exponent -= 1
        quantum = max(exponent, 1 - bias) - fraction
        scaled = value / pow2(quantum)
        quotient, remainder = divmod(scaled.numerator, scaled.denominator)
        tie = 2 * remainder == scaled.denominator
        if 2 * remainder > scaled.denominator or (tie and quotient % 2):
            quotient += 1
        require(record["quantumPower"] == quantum and record["roundedSignificand"] == str(quotient)
                and type(record["tie"]) is bool and record["tie"] == tie, "rounding details mismatch")
    require(set(record) == keys, "unexpected oracle fields")
    return operand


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
    """Lists preserve the published report order for cross-profile digests."""
    return {
        "fixtures": [item for item in report["fixtures"] if not item["oldOptimizer"]],
        "runtimeCases": report["runtimeCases"], "oracles": report["oracles"],
        "oracleAnchors": report["oracleAnchors"],
    }


def expected_cases():
    """Independent acceptance inventory; no test generator is imported."""
    result = {}
    for model, (word, _) in MODELS.items():
        def add(label, routes=ROUTES, status=0, diagnostic=None, mask=0, checked=True,
                stack=None, core_stack=None, fra_size=0, instructions=None,
                baseline=False, old=None, **extra):
            for route in routes:
                name = f"{model}-{label}-{route}"
                contract = dict(extra)
                if stack is not None:
                    contract["expectStackBytes"] = stack
                if fra_size:
                    contract.update(expectFraDefined=False, expectFraSize=fra_size)
                if diagnostic:
                    contract["expectStderrIncludes"] = diagnostic
                result[name] = dict(model=model, label=label, route=route, status=status,
                                    diagnostic=diagnostic, mask=mask, checked=checked,
                                    contract=contract, instructions=instructions,
                                    baseline=baseline, old=old)
                if diagnostic:
                    result[name]["core"] = dict(
                        expectIgnoreMask=mask, expectFraDefined=False,
                        expectFraSize=fra_size, expectStackBytes=stack if stack is not None else core_stack)

        for src, dst, mode in product((4, 8), (4, 8), ("checked", "masked", "unchecked")):
            add(f"cff-{src}-to-{dst}-{mode}", checked=mode != "unchecked",
                mask=1024 if mode == "masked" else 0)
        for src, dst in product((4, 8), repeat=2):
            add(f"legacy-{src}-to-{dst}", baseline=True)
            add(f"call-store-{src}-to-{dst}")
            add(f"fra-{src}-to-{dst}", expectFraWarning=True)
        for src, dst, bit in ((4, 4, 22), (4, 8, 63), (8, 4, 0), (8, 4, 22), (8, 8, 51)):
            add(f"wrong-byte-{src}-to-{dst}-{bit}", status=41)
        add("wrong-stack", routes=("plain",), status=41)
        add("handler")
        add("wrong-handler", routes=("plain",), status=42)
        add("fra-control", expectFraWarning=False)
        for src, raw in product((4, 8), (False, True)):
            add(f"shadow-{src}-raw-{raw}", expectFloatWarning=raw)
        for src, dst in ((2, 2), (3, 14), (4, 16), (8, 2)):
            add(f"fra-invalid-{src}-to-{dst}", status=1, diagnostic="Illegal instruction",
                fra_size=8, stack=src if src in (4, 8) else 4)
        for first, diagnostic in (("arithmetic", "Integer overflow"),
                                  ("explicit", "Conversion error"), ("width", "Illegal instruction")):
            add("first-" + first, status=1, diagnostic=diagnostic,
                core_stack=16 if first == "width" else 0)
        for kind, bits in (("identity-4", 0x3f800000), ("identity-4", 0x7f800001),
                           ("identity-8", 0x7ff0000000000001), ("roundtrip", 0x3f800000),
                           ("roundtrip", 0x80000000), ("roundtrip", 0x7fc00001),
                           ("roundtrip", 0x7f800001), ("narrow-roundtrip", 0x3ff0000010000001)):
            old_count = 2 if kind == "narrow-roundtrip" else 0
            old_status = 41 if kind == "roundtrip" and bits == 0x7f800001 else 0
            add(f"peephole-{kind}-{bits:x}", instructions=0 if kind.startswith("identity") else 2,
                old=(old_status, None, old_count))
        for kind, count, old_count in (("invalid-equal", 1, 0), ("invalid-roundtrip", 2, 0),
                                       ("alias", 1, 1)):
            add("peephole-" + kind, status=1, diagnostic="Illegal instruction", stack=16,
                instructions=count, baseline=kind == "alias",
                old=(1, "Illegal instruction", old_count) if kind == "alias" else (0, None, old_count))
        sign = 1 << (8 * word - 1)
        widths = [(3, 14), (3, 18), (0, 44), (-1, 54), (7, 14), (7, 18),
                  (0, 8), (8, 0), (0, 0), (1, 4), (4, 1), (2, 4), (4, 2),
                  (2, 2), (4, 16), (16, 4), (8, 16), (16, 8), (16, 16),
                  (6, 4), (4, 6), (-1, 8), (8, -1), (-sign, -sign), (sign - 1, sign - 1)]
        for src, dst in widths:
            add(f"invalid-{src}-to-{dst}", status=1, diagnostic="Illegal instruction", stack=16)
        for (src, dst), mode in product(((3, 14), (2, 2), (4, 16), (8, 2)),
                                        ("masked", "unchecked")):
            add(f"invalid-{src}-to-{dst}-{mode}", status=1, diagnostic="Illegal instruction",
                stack=16, checked=mode != "unchecked", mask=1024 if mode == "masked" else 0)
        for src, dst in ((3, 14), (2, 2), (4, 16), (8, 2)):
            add(f"invalid-before-operand-{src}-to-{dst}", status=1,
                diagnostic="Illegal instruction", stack=0)
    require(len(result) == 816, "internal acceptance inventory changed")
    return result


def verify_oracles(report, fixtures, sources):
    oracles = report["oracles"]
    expected_labels = set()
    rows = 0
    cohorts = {}
    for model in MODELS:
        for src, dst in product((4, 8), repeat=2):
            for mode in ("checked", "masked", "unchecked", "legacy"):
                label = (f"{model}-legacy-{src}-to-{dst}" if mode == "legacy"
                         else f"{model}-cff-{src}-to-{dst}-{mode}")
                expected_labels.add(label)
                records = oracles[label]
                require(len(records) == (5 if mode == "legacy" else 106 if src == 4 else 298),
                        label + ": oracle cohort size")
                values = []
                for record in records:
                    require(record["sourceSize"] == src and record["destSize"] == dst,
                            label + ": profile width")
                    values.append(validate_oracle(record))
                require(len(values) == len(set(values)), label + ": duplicate oracle operand")
                if mode != "legacy":
                    cohort = set(values)
                    require(cohorts.setdefault(src, cohort) == cohort, label + ": profile operands differ")
                    fraction, exponent, _ = FORMATS[src]
                    infinity = ((1 << exponent) - 1) << fraction
                    required = {0, 1, (1 << fraction) - 1, 1 << fraction,
                                infinity - 1, infinity, infinity | 1, infinity | (1 << (fraction - 1))}
                    required |= {value | (1 << (8 * src - 1)) for value in required}
                    require(required <= cohort, label + ": missing zero/subnormal/boundary/NaN control")
                for route in ROUTES:
                    name = label + "-" + route
                    source = sources[name]
                    require(source.count(" cff\n") == 2 * len(records), name + ": source conversion count")
                    require(f"srcsize\n con {src}\ndstsize\n con {dst}\n" in source,
                            name + ": runtime-width declarations")
                    for index, record in enumerate(records):
                        for key, prefix in (("operandHex", "a"), ("expectedHex", "e")):
                            encoded = ",".join(f"{value}U1" for value in bytes.fromhex(record[key]))
                            require(source.count(f"\n{prefix}{index}\n rom {encoded}\n") == 1,
                                    name + ": oracle bytes not bound to source")
                rows += len(records)
    require(set(oracles) == expected_labels and len(oracles) == 48 and rows == 7332,
            "oracle profile coverage")
    anchors = report["oracleAnchors"]
    require(len(anchors) == 22, "IEEE anchor count")
    identities = set()
    for anchor in anchors:
        require(set(anchor) == {"sourceSize", "destSize", "operandHex", "expectedHex"},
                "unexpected anchor fields")
        src, dst = anchor["sourceSize"], anchor["destSize"]
        operand, answer = (bytes.fromhex(anchor[key]) for key in ("operandHex", "expectedHex"))
        require(len(operand) == src and len(answer) == dst, "anchor byte width")
        identity = (src, dst, operand)
        require(identity not in identities, "duplicate IEEE anchor")
        identities.add(identity)
        validate_result(int.from_bytes(operand, "little"), src, int.from_bytes(answer, "little"), dst)
    return dict(oracleProfiles=len(oracles), oracleRows=rows, oracleAnchors=len(anchors),
                uniqueBinary32Operands=len(cohorts[4]), uniqueBinary64Operands=len(cohorts[8]))


def check_observation(check, status, diagnostic, observed, label):
    require(check["pass"] is True and check["status"] == status and
            check["stdoutHex"] == "" and check["observed"] == observed,
            label + ": wrong observed status/registers/warnings")
    if diagnostic:
        require('trap "' + diagnostic + '" not caught' in check["stderr"],
                label + ": wrong fatal diagnostic")
    else:
        require(check["stderr"] == "", label + ": unexpected stderr")
    if "expectFraWarning" in observed:
        require((FRA_WARNING in check["messages"]) == observed["expectFraWarning"],
                label + ": FRA warning not reproduced by retained messages")
    if "expectFloatWarning" in observed:
        require((FLOAT_WARNING in check["messages"]) == observed["expectFloatWarning"],
                label + ": floating warning not reproduced by retained messages")
    if diagnostic == "Illegal instruction":
        require(FLOAT_WARNING not in check["messages"], label + ": illegal width read a float")


def verify_report(report, read, baseline=False):
    """Verify one original report. Source provenance is checked by its caller."""
    require(report["schemaVersion"] == 1 and report["status"] == "passed"
            and report["sourceCheckout"] == report["sourceAtEnd"], "unstable/failed qualification")
    source = report["sourceCheckout"]
    require(source["repository"] == "https://github.com/CrispStrobe/ack" and
            re.fullmatch("[0-9a-f]{40}", source["revision"]) and
            re.fullmatch("[0-9a-f]{64}", source["sha256"]) and
            source["excludedPaths"] == EXCLUDED, "invalid source identity")
    require(len(report["tools"]) == (9 if baseline else 6) and
            all(re.fullmatch("[0-9a-f]{64}", value) for value in report["tools"].values()),
            "tool fingerprints")
    tool_names = Counter(Path(name).name for name in report["tools"])
    require(tool_names == dict(em_encode=1, em_decode=1, em_ass=1,
                               em_opt=2 if baseline else 1, em_opt2=2 if baseline else 1,
                               em_int=2 if baseline else 1), "tool profile mismatch")
    fixtures = named(report["fixtures"], "fixtures")
    cases = named(report["runtimeCases"], "runtime contracts")
    checks = named(report["checks"], "checks")
    specs = expected_cases()
    previous = {name + "-baseline" for name, spec in specs.items() if spec["baseline"]} if baseline else set()
    old = {name + "-old-optimizer": spec for name, spec in specs.items()
           if spec["old"] is not None and spec["route"] != "plain"} if baseline else {}
    require(set(cases) == set(specs), "incomplete runtime coverage")
    require(set(fixtures) == set(specs) | set(old), "incomplete fixture coverage")
    require(set(checks) == set(specs) | set(old) | previous, "incomplete predecessor coverage")
    require(len(fixtures) == (882 if baseline else 816) and
            len(checks) == (927 if baseline else 816), "qualification count mismatch")
    sources, encoded_inputs, encoded_by_source = {}, {}, {}
    for name, item in fixtures.items():
        prior = name in old
        spec = old[name] if prior else specs[name]
        route, model = spec["route"], spec["model"]
        require(item["route"] == route and item["checked"] is spec["checked"] and
                item["oldOptimizer"] is prior, name + ": wrong route or TEST mode")
        for key, suffix in (("source", ".e"), ("compact", ".k" if route == "plain" else ".m"),
                            ("image", ".out")):
            require(item[key] == name + suffix and sha(read(safe_name(item[key]))) == item[key + "Sha256"],
                    name + ": wrong " + key + " bytes")
        image = read(item["image"])
        require(len(image) >= 16 and image[:2] == b"\xad\x0e" and
                image[8:12] == bytes((int(model[2]), 0, int(model[3]), 0)), name + ": image model")
        text = read(item["source"]).decode()
        require(text.startswith(f" mes 2,{MODELS[model][0]},{MODELS[model][1]}\n"),
                name + ": source model")
        sources[name] = text
        encoded_hash = sha(read(safe_name(name + ".k")))
        require(encoded_by_source.setdefault(item["sourceSha256"], encoded_hash) == encoded_hash,
                name + ": identical readable input encoded differently")
        if not prior:
            encoded_inputs[name] = encoded_hash
        if prior:
            original = fixtures[name.removesuffix("-old-optimizer")]
            require(item["sourceSha256"] == original["sourceSha256"], name + ": predecessor source differs")
            status, diagnostic, count = spec["old"]
            require(item["conversionInstructions"] == [["cff"]] * count, name + ": old decoded CFF count")
            observed = (dict(expectIgnoreMask=0, expectFraDefined=False, expectFraSize=0,
                             expectStackBytes=16) if diagnostic else {})
            check_observation(checks[name], status, diagnostic, observed, name)
            continue
        if spec["instructions"] is not None and route != "plain":
            require(item["conversionInstructions"] == [["cff"]] * spec["instructions"],
                    name + ": decoded CFF count")
        else:
            require("conversionInstructions" not in item, name + ": unexpected decoded receipt")
        expected = dict(name=name, model=model, image=item["image"], imageSha256=item["imageSha256"],
                        expectStatus=spec["status"], expectStdoutHex="",
                        expectStderrEmpty=spec["diagnostic"] is None, expectIgnoreMask=spec["mask"],
                        **spec["contract"])
        require(cases[name] == expected, name + ": runtime contract differs from independent inventory")
        observed = spec.get("core", {key: value for key, value in spec["contract"].items()
                                    if key in ("expectFraWarning", "expectFloatWarning")})
        check_observation(checks[name], spec["status"], spec["diagnostic"], observed, name)
        if name + "-baseline" in previous:
            check_observation(checks[name + "-baseline"], 0, None, {}, name + "-baseline")
    oracle_summary = verify_oracles(report, fixtures, sources)
    candidates = candidate_records(report)
    return dict(status="passed", checks=len(checks), fixtures=len(fixtures), runtimeContracts=len(cases),
                candidateFixtures=816, predecessorChecks=len(previous) + len(old),
                predecessorInterpreterChecks=len(previous), predecessorOptimizerChecks=len(old),
                verifiedFixtureFiles=3 * len(fixtures) + sum(f["route"] != "plain" for f in fixtures.values()),
                candidateEncodedInputsSha256=digest(encoded_inputs), **oracle_summary,
                fixtureModels=Counter(c["model"] for c in cases.values()),
                fixtureRoutes=Counter(f["route"] for f in candidates["fixtures"]),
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


def verify_zip(path, artifact, checkout, source_hash, bits, retain=None):
    data = path.read_bytes()
    require("sha256:" + sha(data) == artifact["digest"] and len(data) == artifact["size_in_bytes"],
            "original ZIP digest/length mismatch")
    require(artifact["name"] == f"ack-em64-long-{bits}-{checkout}", "wrong native artifact name")
    with zipfile.ZipFile(path) as archive:
        entries = archive.namelist()
        require(len(entries) == len(set(entries)), "duplicate ZIP paths")
        for name in entries:
            safe_name(name)
        prefix = "em-float-convert/"
        selected = [name for name in entries if name.startswith(prefix)]
        require(selected and not any(name.endswith("/int.core") for name in selected),
                "missing CFF evidence or unexpected core")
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
        require(("-m32" in parser["build"]["command"]) == (bits == 32)
                and parser["build"]["status"] == 0, "host probe compiler ABI mismatch")

        def read(name):
            return archive.read(prefix + safe_name(name))

        report_bytes = read("qualification.json")
        report = json.loads(report_bytes)
        source = report["sourceCheckout"]
        require(source["revision"] == checkout and source["sha256"] == source_hash
                and source["dirty"] is False and not source["changedPaths"], "native source mismatch")
        summary = verify_report(report, read, baseline=True)
        members = []
        retained_names = selected + ["em64-parser/qualification.json",
                                    "em64-parser/initializer-parser.c", "em64-parser/initializer-parser"]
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
                       toolSha256=report["tools"], artifactId=artifact["id"], artifactName=artifact["name"],
                       originalZipBytes=len(data), originalZipSha256=sha(data),
                       originalMembers=len(entries), retainedMembers=members,
                       retainedInventorySha256=digest(members))
    return summary, report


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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("artifacts", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--retain", type=Path,
                        help="fresh destination for original CFF/probe members, excluding raw cores")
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
                and any(step["name"] == "Check CFF widths, IEEE rounding and optimizer agreement"
                        for step in job["steps"]), "native CFF job mismatch")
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
        "all retained source/compact/image bytes, independent exact-rational nearest-neighbor "
        "and NaN-policy checks, explicit masks/FRA/float warnings and numeric core registers, "
        "old-optimizer and interpreter observations, and identical candidate dictionaries. "
        "Tool hashes are original job observations; native raw core bodies are absent by design. "
        "The installed SDK and public Node/browser replay require their own audit.")
    output = args.output or folder / "em-cff-native.json"
    output.write_text(json.dumps(receipt, indent=2) + "\n")
    if args.retain:
        (args.retain / "em-cff-native.json").write_bytes(output.read_bytes())
    print(json.dumps({key: receipt[key] for key in
                      ("status", "head", "tree", "runId", "identicalCandidateFixtures",
                       "identicalRuntimeContracts", "candidateFixturesSha256",
                       "runtimeContractsSha256")}, indent=2))


if __name__ == "__main__":
    main()
