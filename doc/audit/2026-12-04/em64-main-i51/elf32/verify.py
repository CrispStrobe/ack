"""Verify archived observations using only the Python standard library."""
import collections
import hashlib
import json
from pathlib import Path
import tarfile

root = Path(__file__).resolve().parent
summary = json.loads((root / "summary.json").read_text())
archive_path = root / "evidence.tar.xz"
digest = hashlib.sha256
with tarfile.open(archive_path, "r:xz") as archive:
    def contents(name):
        return archive.extractfile(name).read()

    for name, suite in summary["suites"].items():
        prefix = f"em64-{name}/"
        raw = contents(prefix + "qualification.json")
        assert digest(raw).hexdigest() == suite["reportSha256"]
        report = json.loads(raw)
        if name == "parser":
            assert report["hostLongBits"] == 32 and report["pass"]
            assert len(report["cases"]) == 343 and all(c["pass"] for c in report["cases"])
            continue
        assert report["status"] == "passed" and report["checks"]
        assert all(check["pass"] for check in report["checks"])
        assert len(report["checks"]) == suite["checks"]
        assert len(report["commands"]) == suite["commandCount"]
        for case in report["runtimeCases"]:
            assert digest(contents(prefix + case["image"])).hexdigest() == case["imageSha256"]
        assert collections.Counter(x["model"] for x in report["runtimeCases"]) == suite["publishedRuntimeImages"]
        assert report["sourceCheckout"] == report["sourceAtEnd"] == suite["source"]
        assert report["baselineSource"] == suite["exactPredecessor"]
        assert report["sourceCheckout"]["dirty"] is report["baselineSource"]["dirty"] is False
    for source, stamp in summary["builds"].items():
        assert digest(contents(source + ".log")).hexdigest() == stamp["buildLogSha256"]
print("Verified archived report digests, all parser and runtime assertions, all 177 published image hashes, source and build identities.")
