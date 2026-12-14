#!/usr/bin/env python3
"""Offline validator for the CIF/CUF native jobs.

Run in a Git checkout containing both original PR revisions. The argument is
a directory with metadata.json (run, job and artifact data) and 32.zip, 64.zip.
The tool reads only relevant artifact members and writes no raw core bytes.
"""
import hashlib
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


def validate_oracle(record):
    op = record["operation"]
    src, dst = record["sourceSize"], record["destSize"]
    value = int(record["operand"])
    require(value.to_bytes(src, "little", signed=op == "cif").hex() == record["operandHex"], record)
    # Independently decode the reported pattern into an exact rational.
    # Verify distances to both neighbors and reject ties on odd significands.
    fraction, bias = {4: (23, 127), 8: (52, 1023)}[dst]
    bits = int.from_bytes(bytes.fromhex(record["expectedHex"]), "little")
    sign, bits = divmod(bits, 1 << (8 * dst - 1))
    require(sign == int(value < 0), record)
    if not value:
        require(bits == 0 and record["roundedInteger"] == "0" and not record["tie"], record)
        return

    def decode(pattern):
        exponent, mantissa = divmod(pattern, 1 << fraction)
        require(0 < exponent < 2 * bias + 1, record)
        return ((1 << fraction) + mantissa) * Fraction(2) ** (exponent - bias - fraction)

    number = decode(bits)
    require(number == abs(int(record["roundedInteger"])) and
            (int(record["roundedInteger"]) < 0) == bool(sign), record)
    distance = abs(number - abs(value))
    other = min(abs(decode(bits + offset) - abs(value)) for offset in (-1, 1))
    require(distance < other or (distance == other and not bits % 2), record)
    require(record["tie"] == (distance == other), record)


def verify_report(report, read, baseline=True):
    checks, fixtures, cases = [
        {item["name"]: item for item in report[key]}
        for key in ("checks", "fixtures", "runtimeCases")]
    expected_count = 1122 if baseline else 936
    require(len(fixtures) == len(report["fixtures"]) == 936 and
            len(cases) == len(report["runtimeCases"]) == 936 and
            len(checks) == len(report["checks"]) == expected_count, "incomplete or duplicate cases")
    require(fixtures.keys() == cases.keys(), "cases differ from fixtures")
    require(all(check["pass"] and not check["stdoutHex"] for check in checks.values()), "failed checks")
    require(len(report["tools"]) == (7 if baseline else 6) and
            all(re.fullmatch("[0-9a-f]{64}", value) for value in report["tools"].values()), "tool hashes")
    require(Counter(c["model"] for c in cases.values()) == dict(em22=312, em24=312, em44=312),
            "model coverage")
    baseline_kinds, masks, fatal_masks = Counter(), Counter(), Counter()
    zero = Counter()
    for name, case in cases.items():
        item = fixtures[name]
        model = case["model"]
        route = item["route"]
        require(route in ("plain", "em_opt", "em_opt2"), name)
        require(name.startswith(model + "-") and name.endswith("-" + route), name)
        for kind, suffix in (("source", ".e"), ("compact", ".k" if route == "plain" else ".m"),
                             ("image", ".out")):
            require(item[kind] == name + suffix and sha(read(item[kind])) == item[kind + "Sha256"], name)
        image = read(item["image"])
        require(image[:2] == b"\xad\x0e" and
                image[8:12] == bytes([int(model[2]), 0, int(model[3]), 0]), name)
        require(case["image"] == item["image"] and case["imageSha256"] == item["imageSha256"], name)
        require(item["checked"] == ("-unchecked-" not in name), name)
        if "-cif-zero-" in name and route != "plain":
            dst = int(name.split("-")[3])
            expected = [["zrf", str(dst)]] if dst in (4, 8) else [["cif"]]
            require(item["conversionInstructions"] == expected, name)
            zero[expected[0][0]] += 1
        check = checks[name]
        require(check["status"] == case["expectStatus"] and check["stdoutHex"] == case["expectStdoutHex"]
                and bool(check["stderr"]) != case["expectStderrEmpty"], name)
        expected_mask = 1024 if "-masked-" in name else 0
        require(case["expectIgnoreMask"] == expected_mask, name)
        masks[expected_mask] += 1
        fatal = "-invalid-" in name or "-first-" in name or re.search(r"-cif-zero-(0|2|16)-", name)
        if fatal:
            expected = ("Integer overflow" if "-first-arithmetic-" in name
                        else "Conversion error" if "-first-explicit-" in name else "Illegal instruction")
            require(check["status"] == 1 and expected == case["expectStderrIncludes"] and
                    'trap "' + expected + '" not caught' in check["stderr"], name)
            fatal_masks[expected_mask] += 1
            require(check["observed"]["expectIgnoreMask"] == expected_mask, name)
            if "-invalid-" in name:
                size = 0 if "-before-operand-" in name else 8 if "-fra-" in name else 16
                require(check["observed"]["expectStackBytes"] == case["expectStackBytes"] == size, name)
            if "-fra-" in name:
                require(check["observed"]["expectFraDefined"] == case["expectFraDefined"] == False
                        and check["observed"]["expectFraSize"] == case["expectFraSize"] == 8, name)
        else:
            status = 42 if "-wrong-handler-" in name else 41 if "-wrong-" in name else 0
            require(check["status"] == status and not check["stderr"], name)
            if "-fra-" in name:
                warning = "Returned function result may be garbled" in check["messages"]
                require(warning == case["expectFraWarning"] == ("-fra-control-" not in name), name)
        if baseline:
            before = name + "-baseline"
            label = name.rsplit("-", 1)[0]
            if label in report["oracles"] or label.endswith("-invalid-3-to-14"):
                prior = checks[before]
                if "-invalid-" in label:
                    kind = "legacyWidthAlias"
                elif "-8-to-" in label:
                    kind = "eightByteRefusal"
                else:
                    kind = "unchangedNarrow"
                baseline_kinds[kind] += 1
                if kind == "eightByteRefusal":
                    require(prior["status"] == 1 and 'trap "Illegal instruction" not caught' in prior["stderr"], name)
                else:
                    require(prior["status"] == 0 and not prior["stderr"], name)
            else:
                require(before not in checks, name)


    if baseline:
        require(baseline_kinds == dict(eightByteRefusal=108, unchangedNarrow=60, legacyWidthAlias=18),
                "baseline coverage")
    require(zero == dict(zrf=12, cif=18), "zero-fold coverage")
    require(masks == {0: 864, 1024: 72} and fatal_masks == {0: 597, 1024: 36}, "mask coverage")
    oracles = report["oracles"]
    rows = 0
    expected_hex = dict(cif=(4611686293305294849, "0100805e"),
                        cuf=(9223372586610589697, "0100005f"))
    for model in ("em22", "em24", "em44"):
        for op in ("cif", "cuf"):
            for src in ((4, 8) if model == "em44" else (2, 4, 8)):
                for dst in (4, 8):
                    for mode in (("checked", "masked", "unchecked") if src == 8 else ("checked",)):
                        label = f"{model}-{op}-{src}-to-{dst}-{mode}"
                        records = oracles[label]
                        inputs = {int(row["operand"]): row for row in records}
                        require(len(inputs) == len(records), label)
                        limit = 1 << (8 * src - (op == "cif"))
                        require(min(inputs) == (-limit if op == "cif" else 0) and
                                max(inputs) == limit - 1 and 0 in inputs and 1 in inputs, label)
                        if src == 8 and dst == 4:
                            value, pattern = expected_hex[op]
                            require(inputs[value]["expectedHex"] == pattern, label)
                        for item in records:
                            require((item["sourceSize"], item["destSize"], item["operation"])
                                    == (src, dst, op), label)
                            validate_oracle(item)
                        rows += len(records)
                        for route in ("plain", "em_opt", "em_opt2"):
                            fixture = fixtures[label + "-" + route]
                            source = read(fixture["source"]).decode()
                            require(source.count(f" {op}\n") == 2 * len(records), label)
                            for i, item in enumerate(records):
                                for key, prefix in (("operandHex", "a"), ("expectedHex", "e")):
                                    data = ",".join(f"{b}U1" for b in bytes.fromhex(item[key]))
                                    require(f"\n{prefix}{i}\n rom {data}\n" in source, label)
    require(rows == 3365 and len(oracles) == 56, "oracle coverage")
    return dict(checks=len(checks), fixtures=len(fixtures), runtimeContracts=len(cases),
                predecessorChecks=sum(baseline_kinds.values()), predecessorKinds=baseline_kinds,
                oracleProfiles=len(oracles), oracleRows=rows,
                verifiedFixtureFiles=len(fixtures)*3, fixtureRoutes=Counter(x["route"] for x in fixtures.values()),
                fixtureModels=Counter(c["model"] for c in cases.values()),
                explicitIgnoreMaskContracts=masks, fatalIgnoreMaskContracts=fatal_masks,
                fraWarningsChecked=sum("expectFraWarning" in c for c in cases.values()),
                fraTrapRegistersChecked=sum("expectFraDefined" in c for c in cases.values()),
                trapStackSizesChecked=sum("expectStackBytes" in c for c in cases.values()),
                decodedZeroInstructions=zero)


def verify_zip(path, artifact, checkout, source_hash, bits):
    raw = path.read_bytes()
    require("sha256:" + sha(raw) == artifact["digest"] and len(raw) == artifact["size_in_bytes"],
            "ZIP integrity")
    with zipfile.ZipFile(path) as z:
        entries = z.namelist()
        require(len(entries) == len(set(entries)), "duplicate ZIP names")
        require(artifact["name"] == f"ack-em64-long-{bits}-{checkout}", "wrong artifact name")
        parser = z.read("em64-parser/qualification.json")
        probe = json.loads(parser)
        require(probe["pass"] and probe["hostWidthMatches"] and probe["hostLongBits"] == bits
                and all(case["pass"] for case in probe["cases"]), "host width")
        require(probe["sourceSha256"] == sha(git("show", checkout + ":util/ass/assci.c")) and
                probe["harnessSha256"] == sha(z.read("em64-parser/initializer-parser.c")), "probe source")
        elf = z.read("em64-parser/initializer-parser")
        require(elf[:5] == b"\x7fELF" + bytes([bits // 32]), "host ELF class")
        prefix = "em64-integer-float/"
        require(not any(n.startswith(prefix) and n.endswith("/int.core") for n in entries),
                "unexpected native core in integer-float evidence")

        def read(name):
            return z.read(prefix + name)

        data = read("qualification.json")
        report = json.loads(data)
        require(report["status"] == "passed" and report["sourceCheckout"] == report["sourceAtEnd"],
                "native qualification")
        src = report["sourceCheckout"]
        require(src["repository"] == "https://github.com/CrispStrobe/ack" and
                src["revision"] == checkout and src["sha256"] == source_hash and
                not src["dirty"] and not src["changedPaths"], "source inventory mismatch")
        summary = verify_report(report, read)
        summary.update(status="passed", reportSha256=sha(data),
                       actualHostLongBits=bits, parserReportSha256=sha(parser), parserElfClass=elf[4],
                       toolSha256=report["tools"], artifactId=artifact["id"], artifactName=artifact["name"],
                       originalZipBytes=len(raw), originalZipSha256=sha(raw), originalMembers=len(entries))
    return summary, report


def main():
    folder = Path(sys.argv[1])
    metadata = json.loads((folder / "metadata.json").read_text())
    head, checkout = metadata["head"], metadata["checkout"]
    require(tree(head) == tree(checkout), "PR merge and head differ")
    require("parent " + head in git("cat-file", "commit", checkout).decode().splitlines(), "wrong parent")
    source_hash, count = inventory(head)
    receipt = dict(schemaVersion=1, status="passed", repository="CrispStrobe/ack",
                   head=head, tree=tree(head), checkout=checkout, runId=metadata["runId"],
                   sourceInventorySha256=source_hash, sourceFiles=count, profiles={})
    reports = []
    for bits in (32, 64):
        profile = metadata["profiles"][str(bits)]
        job, artifact = profile["job"], profile["artifact"]
        require(job["conclusion"] == "success" and job["name"] == f"native-long-{bits}"
                and job["run_id"] == metadata["runId"] and
                any("Check CIF and CUF" in step["name"] and step["conclusion"] == "success"
                    for step in job["steps"]), "native job")
        require(artifact["workflow_run"]["id"] == metadata["runId"] and
                artifact["workflow_run"]["head_sha"] == head, "artifact provenance")
        summary, report = verify_zip(folder / f"{bits}.zip", profile["artifact"], checkout,
                                     source_hash, bits)
        summary["jobId"] = profile["job"]["id"]
        receipt["profiles"][str(bits)] = summary
        reports.append(report)
    for field in ("fixtures", "oracles", "runtimeCases"):
        require(reports[0][field] == reports[1][field], "profiles disagree on " + field)
    receipt.update(identicalFixtureImages=len(reports[0]["fixtures"]),
                   identicalRuntimeContracts=len(reports[0]["runtimeCases"]),
                   fixturesSha256=digest(reports[0]["fixtures"]),
                   runtimeContractsSha256=digest(reports[0]["runtimeCases"]),
                   scope=("Original artifact digests, Git inventory, parser host widths and ELF classes, "
                          "fixture and result hashes, rational IEEE rounding and cross-profile identity. "
                          "Tool hashes are recorded from the jobs. Installed SDK and public replay are separate."))
    (folder / "em64-integer-float-native.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(json.dumps(receipt, indent=2))


if __name__ == "__main__":
    main()
