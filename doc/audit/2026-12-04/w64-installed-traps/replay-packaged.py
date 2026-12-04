#!/usr/bin/env python3
"""Replay the retained inputs on the exact standalone runner and all four Wasm hosts."""

import argparse
import asyncio
import gzip
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import zipfile


EVIDENCE = Path(__file__).resolve().parent
ROOT = EVIDENCE.parents[3]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", required=True, type=Path, help="combined standalone runner ZIP")
    parser.add_argument("--output", required=True, type=Path, help="directory for replay observations")
    args = parser.parse_args()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    driver_path = ROOT / "scripts/test-wasm-em64.py"
    sys.path.insert(0, str(driver_path.parent))
    spec = importlib.util.spec_from_file_location("em64_driver", driver_path)
    driver = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(driver)
    identity = json.loads((EVIDENCE / "portable/input-identities.json").read_bytes())
    cases = gzip.decompress((EVIDENCE / "portable/runner-cases.json.gz").read_bytes())
    with tempfile.TemporaryDirectory() as temporary, args.archive.open("rb") as archive:
        work = Path(temporary)
        if hashlib.file_digest(archive, "sha256").hexdigest() != identity["runnerArchiveSha256"]:
            parser.error("runner ZIP differs from the recorded package")
        if hashlib.sha256(cases).hexdigest() != identity["caseFileSha256"]:
            parser.error("input cases differ from the recorded payload")
        for path, key in ((driver_path, "publicBrowserDriverSha256"), (driver.HARNESS, "publicHarnessSha256")):
            if hashlib.sha256(path.read_bytes()).hexdigest() != identity[key]:
                parser.error(f"qualification harness differs from the recorded version: {path}")
        package = work / "runner"
        with zipfile.ZipFile(archive) as sdk:
            sdk.extractall(package)
        case_file = work / "cases.json"
        case_file.write_bytes(cases)
        payload = json.loads(cases)
        node_output = output / "node.json"
        subprocess.run(["node", driver.HARNESS, package, case_file, node_output], check=True)
        driver.verify_result(json.loads(node_output.read_bytes()), payload)
        for browser in ("chromium", "firefox", "webkit"):
            options = SimpleNamespace(browser=browser, package=package, output=output, timeout=600)
            report = asyncio.run(driver.browser_suite(options, case_file))
            driver.verify_result(report, payload)
            (output / (browser + ".json")).write_text(json.dumps(report, indent=2) + "\n")
            print(browser, report["summary"])


if __name__ == "__main__":
    main()
