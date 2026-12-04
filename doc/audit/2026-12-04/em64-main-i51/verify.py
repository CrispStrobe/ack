"""Compare original local qualification outputs; run with Python 3 from a Git checkout."""
from collections import Counter
from functools import lru_cache
from hashlib import sha256
from pathlib import Path
import json
import re
import subprocess
import tarfile


ROOT = Path(__file__).resolve().parent
SOURCE = "9875446c9900bb010847977123702416010013b7"
TREE = "9a9517e9b980dd8a467ebccfed7cce0c073d01ee"
MAIN = "d4a11b4828d5b6a0f500d9d63bfef38641b0eb4f"
BASE = {"values": "5d761e53bfd296d1a7b65bbce55cebf550f1e4c2",
        "unsigned": "55b684ba37ca87bd9177c588c2a19c7ab48295f1"}
PARTS = {"stc12": 0, "stc15": 1, "stc89": 2, "stc15w": 3, "mcs51": 2}


def digest(data):
    return sha256(data).hexdigest()


@lru_cache(maxsize=None)
def git(*args):
    return subprocess.check_output(["git", "-C", str(ROOT), *args])


def members(path):
    with tarfile.open(ROOT / path, "r:xz") as archive:
        data = {}
        for info in archive:
            if info.isdir():
                continue
            assert info.isfile() and info.name not in data, info.name
            data[info.name] = archive.extractfile(info).read()
        return data


def elf(data, bits, machine):
    assert data[:4] == b"\x7fELF" and data[4] == {32: 1, 64: 2}[bits]
    assert data[5] == 1 and int.from_bytes(data[18:20], "little") == machine


def run_oracles(report):
    compared = 0
    ops = {"adu": lambda a,b: a+b, "sbu": lambda a,b: a-b, "mlu": lambda a,b: a*b,
           "dvu": lambda a,b: a//b, "rmu": lambda a,b: a%b}
    for cases in report["oracles"].values():
        for c in cases:
            if "decimal" in c:
                value = int(c["decimal"]) % (1 << 64)
                assert value.to_bytes(8, "little").hex() == c["bytesHex"]
            else:
                a, b = int(c["left"]), int(c["right"])
                op = c["instruction"]
                if op in ("cmi", "cmu"):
                    value = (a > b) - (a < b)
                else:
                    value = ops[op](a, b) % (1 << (8 * c.get("width", 8)))
                assert value == int(c["expected"])
                if "expectedBytesHex" in c:
                    assert value.to_bytes(8, "little").hex() == c["expectedBytesHex"]
            compared += 1
    return compared


def compare_em():
    arches = {32: members("elf32/evidence.tar.xz"), 64: members("elf64.tar.xz")}
    parsers = []
    for bits, data in arches.items():
        prefix = ("em64-" if bits == 32 else "") + "parser/"
        q = json.loads(data[prefix + "qualification.json"])
        elf(data[prefix + "initializer-parser"], bits, 3 if bits == 32 else 62)
        assert q["hostLongBits"] == bits and q["hostWidthMatches"] and q["pass"]
        assert q["sourceSha256"] == digest(git("show", SOURCE + ":" + q["source"]))
        assert q["harnessSha256"] == digest(data[prefix + "initializer-parser.c"])
        assert len(q["cases"]) == 343 and all(c["pass"] and c["stdout"] == c["expected"] for c in q["cases"])
        parsers.append(q["cases"])
    assert parsers[0] == parsers[1]
    summary = {}
    for suite, predecessor in BASE.items():
        prefix = suite + "/"
        report32 = json.loads(arches[32]["em64-" + prefix + "qualification.json"])
        report64 = json.loads(arches[64][prefix + "qualification.json"])
        for r in [report32, report64]:
            assert r["sourceCheckout"] == r["sourceAtEnd"] == report32["sourceCheckout"]
            assert r["sourceCheckout"]["revision"] == SOURCE and not r["sourceCheckout"]["dirty"]
            assert r["baselineSource"] == report32["baselineSource"]
            assert r["baselineSource"]["revision"] == predecessor and not r["baselineSource"]["dirty"]
            assert r["status"] == "passed" and all(c["pass"] for c in r["checks"])
            assert len(r["checks"]) == {"values": 76, "unsigned": 223}[suite]
        assert report32["oracles"] == report64["oracles"]
        # Match by model, named fixture (including optimizer route) and load-image filename.
        index = lambda r: {(c["model"], c["name"], c["image"]): c for c in r["runtimeCases"]}
        left, right = index(report32), index(report64)
        assert left == right and len(left) == len(report32["runtimeCases"]) == len(report64["runtimeCases"])
        for (_, _, path), case in left.items():
            raw = arches[32]["em64-" + prefix + path]
            assert raw == arches[64][prefix + path] and digest(raw) == case["imageSha256"]
        by_model = Counter(k[0] for k in left)
        assert by_model == dict.fromkeys(["em22","em24","em44"], 12 if suite == "values" else 47)
        for path, sha in report64["tools"].items():
            source_dir = Path(path).parents[4].name
            section = {"ack":"current","w64base":"prevalues","w64arithbase":"prearithmetic"}[source_dir]
            tool = arches[64]["tools/" + section + "/" + Path(path).name]
            elf(tool, 64, 62)
            assert digest(tool) == sha
        files = {p for p in arches[64] if p.startswith(prefix) and p.endswith((".m",".out",".k",".e"))}
        assert files == {p[5:] for p in arches[32] if p.startswith("em64-" + prefix) and p.endswith((".m",".out",".k",".e"))}
        for p in files:
            assert arches[64][p] == arches[32]["em64-" + p], p
        summary[suite] = {"checksPerHost": len(report64["checks"]), "publishedImagesPerModel": dict(by_model),
                          "oraclesRecomputedPerHost": run_oracles(report64),
                          "matchedFileTypes": dict(sorted(Counter(Path(n).suffix for n in files).items()))}
    return summary


def intel_hex_end(image):
    end = 0
    for line in image.splitlines():
        assert line.startswith(b":")
        record = bytes.fromhex(line[1:].decode("ascii"))
        assert len(record) == record[0] + 5 and sum(record) % 256 == 0
        if record[3] == 0:
            end = max(end, int.from_bytes(record[1:3], "big") + record[0])
        else:
            assert record[3] == 1
    return end


def compare_i51():
    data = members("i51.tar.xz")
    ab = json.loads(data["A-B/qualification.json"])
    stages = json.loads(data["stage-inventories.json"])
    before, after = stages["before"], stages["after"]
    assert set(before) == set(after) and len(after) == 236
    differences = {k for k in after if after[k] != before[k]}
    assert differences == {"lib/ack/" + part + "/be" for part in PARTS} == set(ab["stageDifferencePaths"])
    assert {before[k] for k in differences} == {digest(data["A-B/before-be"])} == {ab["beforeBackendSha256"]}
    assert {after[k] for k in differences} == {digest(data["A-B/after-be"])} == {ab["afterBackendSha256"]}
    assert ab["beforeSource"] == MAIN and ab["afterSource"] == SOURCE and ab["afterTree"] == TREE
    assert ab["trackedDirtyState"] == "" and ab["status"] == "pass"
    assert ab["runnerSource"] == "df59238dbd557083b1270a1f8d615099431b722a"
    assert digest(git("show", SOURCE+":scripts/stc12-run/emu8051-run.c")) == ab["runnerAdapterSha256"]
    for p, raw in data.items():
        if p.startswith("A-B/before-src/"):
            assert raw == git("show", MAIN + ":" + p.removeprefix("A-B/before-src/"))
    assert data["A-B/setjmpvolatile.c"] == git("show", SOURCE + ":mach/i51/tests/setjmpvolatile.c")
    assert all(digest(data["A-B/" + p]) == ab[key] for p,key in [
        ("setjmpvolatile.c","fixtureSha256"), ("nonvolatile-control.c","controlSha256"), ("qualify.py","harnessSha256")])
    finish = b"@@FINISHED\n\0"
    fails = b"@@FAIL 0x34\n@@FAIL 0x35\n@@FAIL 0x36\n" + finish
    pairs = {}
    for row in ab["cases"]:
        target, flag, scenario, backend = [row[p] for p in ("platform","optimization","scenario","backend")]
        key = (target,flag,scenario,backend)
        assert key not in pairs and PARTS[target] == row["part"]
        assert flag in ("-O0","-O","-O2","-O3") and scenario in ("volatile","nonvolatile") and backend in ("before","after")
        img = data["A-B/" + row["imagePath"]]
        assert row["compile"]["exitCode"] == 0 and digest(img) == row["imageSha256"]
        assert digest(data["A-B/cases/"+target+"/test.o"]) == row["testObjectSha256"]
        run = row["run"]
        assert run["exitCode"] == 0 and not run["stderr"] and flag in row["compile"]["command"]
        assert run["command"][1:5] == ["-p",str(PARTS[target]),"-n","200000000"]
        broken = scenario == "volatile" and backend == "before"
        assert bytes.fromhex(run["stdoutHex"]) == (fails if broken else finish)
        assert row["status"] == ("runtime-failed" if broken else "pass")
        pairs[key] = img
    assert len(pairs) == 80
    for (target,flag,scenario,backend),img in pairs.items():
        if scenario == "nonvolatile":
            assert img == pairs[(target,flag,scenario,"after")]
    suite_summary = {}
    for target,part in PARTS.items():
        root = "suite/" + target + "/"
        suite = json.loads(data[root + "qualification.json"])
        assert suite["status"] == "passed" and suite["sourceRevision"] == SOURCE and suite["target"] == target
        assert int(suite["part"]) == part and suite["stagingSha256"] == after and suite["runnerSha256"] == ab["runnerSha256"]
        assert digest(data["suite-harness.py"]) == suite["harnessSha256"] == digest(git("show",SOURCE+":scripts/i51-suite.py"))
        counts = Counter()
        assert len({c["name"] for c in suite["cases"]}) == len(suite["cases"]) == 81
        for row in suite["cases"]:
            name = row["name"].split("/")[-1]
            if row["result"] == "skipped":
                assert name in suite["skippedTests"] and "compile" not in row and "run" not in row
                counts["skipped"] += 1
                continue
            assert row["sourceSha256"] == digest(git("show",SOURCE+":"+row["source"]))
            assert row["testLibrarySha256"] == digest(git("show",SOURCE+":tests/plat/lib/test.c"))
            compile_step = row["compile"]
            if compile_step["exitCode"] != 0:
                assert row["result"] == "no-mem (expected)" and name in suite["noMemoryExpected"]
                assert "run" not in row
                diagnostic = compile_step["stderr"].strip().split(": ")[-1]
                ram = re.fullmatch(r"data and bss end at (0x[0-9a-f]+); the limit is (0x[0-9a-f]+) \(RAM below the stack\)\.", diagnostic)
                image_size = re.fullmatch(r"image is (\d+) bytes; the limit is (\d+)\.", diagnostic)
                limit = ram or image_size
                assert limit and int(limit[1], 0) > int(limit[2], 0)
                counts["linkCapacity"] += 1
                continue
            image = data[root + row["imagePath"]]
            assert intel_hex_end(image) == row["imageBytes"] and digest(image) == row["artifactSha256"]
            run = row["run"]
            assert run["exitCode"] == 0 and not run["stderrHex"] and run["command"][1:3] == ["-p",str(part)]
            stdout = bytes.fromhex(run["stdoutHex"])
            if row["result"] == "pass":
                assert stdout.endswith(finish) and b"@@FAIL" not in stdout
                counts["passed"] += 1
            else:
                assert row["result"] == "no-mem (expected)" and name in suite["noMemoryExpected"]
                if stdout == b": error number 17\n\x12":
                    assert name == "newdispose" and row["source"].endswith(".p")
                    counts["pascalHeapLimit"] += 1
                else:
                    assert stdout == b"\x10\xed"
                    counts["runtimeMemoryTrap"] += 1
        assert counts["passed"] == suite["summary"]["passed"] == suite["summary"]["executed"]
        assert counts["linkCapacity"] + counts["pascalHeapLimit"] + counts["runtimeMemoryTrap"] == suite["summary"]["noMemoryExpected"]
        assert counts["skipped"] == suite["summary"]["skipped"]
        suite_summary[target] = dict(counts)
    return suite_summary


if __name__ == "__main__":
    assert git("rev-parse", SOURCE+"^{tree}").decode().strip() == TREE
    result = {"source": SOURCE,"tree":TREE,"crossHost":compare_em(),"i51":compare_i51(),
              "i51ControlledBackendExperiment":{"volatileFailedBefore":20,"volatilePassedAfter":20,
                                                "nonvolatilePasses":40,"identicalNonvolatilePairs":20}}
    print(json.dumps(result,indent=2)+"\n", end="")
