#!/usr/bin/env python3
"""Capture public GitHub metadata without modifying repository or CI state."""

import argparse
import concurrent.futures
import datetime
import hashlib
import json
from pathlib import Path
import urllib.request


BASE = "https://api.github.com/repos/CrispStrobe/ack/"
ENDPOINTS = {
    "cross-host-run.json": "actions/runs/46843274823",
    "cross-host-jobs.json": "actions/runs/46843274823/jobs?per_page=100",
    "cross-host-artifacts.json": "actions/runs/46843274823/artifacts?per_page=100",
    "main-release-run.json": "actions/runs/46841265535",
    "main-release-jobs.json": "actions/runs/46841265535/jobs?per_page=100",
    "main-release-artifacts.json": "actions/runs/46841265535/artifacts?per_page=100",
    "cross-host-macos-annotations.json": "check-runs/143329040824/annotations?per_page=100",
    "main-release-windows-annotations.json": "check-runs/143342280129/annotations?per_page=100",
    "synthetic-commit.json": "git/commits/403974c55c23b173d8b841c66f9feb2c19b7f76c",
    "head-commit.json": "git/commits/55ef2c5f753db1713ffcad83e774e95ad441ab99",
    "compiler-commit.json": "git/commits/c97d283d8df9c5500991f0750dde1b30de3207ed",
    "pull-request.json": "pulls/113",
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)

    def fetch(item):
        filename, endpoint = item
        request = urllib.request.Request(BASE + endpoint, headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": "ACK-readonly-native-windows-audit",
        })
        with urllib.request.urlopen(request, timeout=30) as response:
            data = response.read()
            status = response.status
            server_date = response.headers.get("Date")
        json.loads(data)
        (args.output / filename).write_bytes(data)
        return {"file": filename, "url": BASE + endpoint, "status": status,
                "observedAt": datetime.datetime.now(datetime.timezone.utc).isoformat(),
                "serverDate": server_date, "bytes": len(data),
                "sha256": hashlib.sha256(data).hexdigest()}

    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
        records = list(pool.map(fetch, sorted(ENDPOINTS.items())))
    (args.output / "capture.json").write_text(json.dumps({
        "scope": "Public read-only API observations; no jobs retried, dispatched or modified",
        "records": records,
    }, indent=2) + "\n")
    print(json.dumps({"captured": len(records), "output": str(args.output)}))


if __name__ == "__main__":
    main()
