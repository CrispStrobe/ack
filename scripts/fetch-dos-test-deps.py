#!/usr/bin/env python3
"""Provision the pinned external DOSBox-X/CWSDPMI regression dependencies.

Debian binary packages are hash checked and extracted privately with dpkg-deb;
no maintainer script or system package installation is performed. Host shared
libraries can be installed from the runner's distribution using the explicit
--apt-dependencies list. This script supports Linux x86_64 with glibc >= 2.38.
"""
import argparse
import concurrent.futures
import hashlib
from http.client import IncompleteRead
import json
import os
from pathlib import Path
import platform
import re
import shlex
import subprocess
import tempfile
import time
import urllib.error
import urllib.request
import zipfile

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "tests/occam/dos-test-dependencies.json"
HOST_PACKAGES = (
    "libasound2t64", "libc6", "libdbus-1-3", "libfreetype6", "libgcc-s1",
    "libgl1", "libglib2.0-0t64", "libgomp1", "libinstpatch-1.0-2",
    "libjack-jackd2-0", "libogg0", "libopus0", "libpipewire-0.3-0t64",
    "libpulse0", "libreadline8t64", "libsdl2-2.0-0", "libsndfile1",
    "libssl3t64", "libstdc++6", "libx11-6", "libxkbfile1", "libxrandr2",
)
CWS_BINARY_SHA256 = "2de899fecaa90632b8b9bdfc0305cb0375e59ae252c37e32d06c1ed3f98a8f44"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def fetch_archive(url):
    for attempt in range(3):
        try:
            with urllib.request.urlopen(url, timeout=60) as response:
                return response.read()
        except (urllib.error.URLError, TimeoutError, ConnectionError, IncompleteRead) as error:
            if isinstance(error, urllib.error.HTTPError) and error.code != 429 and error.code < 500:
                raise
            if attempt == 2:
                raise RuntimeError(f"could not download DOS test archive: {url}") from error
            time.sleep(attempt + 1)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apt-dependencies", action="store_true")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--cache", type=Path, help="optional existing archive cache; every byte is rechecked")
    args = parser.parse_args()
    if args.apt_dependencies:
        print(" ".join(HOST_PACKAGES))
        return
    if not args.output:
        parser.error("--output is required")
    if platform.system() != "Linux" or platform.machine() not in ("x86_64", "amd64"):
        parser.error("the pinned Debian runtime is for Linux x86_64")
    output = args.output.resolve()
    if output.exists():
        parser.error("use a fresh output directory")
    output.mkdir(parents=True)
    cache = args.cache.resolve() if args.cache else output / "downloads"
    cache.mkdir(parents=True, exist_ok=True)
    manifest = json.loads(MANIFEST.read_text())
    requests = [(row["url"], row["SHA256"]) for row in manifest["debianPackages"]]
    requests.append((manifest["cwsdpmi"]["url"], manifest["cwsdpmi"]["sha256"]))

    def download(request):
        url, digest = request
        path = cache / url.rsplit("/", 1)[1]
        if not path.is_file() or sha(path) != digest:
            data = fetch_archive(url)
            if hashlib.sha256(data).hexdigest() != digest:
                raise RuntimeError("download hash mismatch: " + url)
            with tempfile.NamedTemporaryFile(dir=cache, delete=False) as pending:
                temporary = Path(pending.name)
                try:
                    pending.write(data)
                    pending.close()
                    temporary.replace(path)
                finally:
                    temporary.unlink(missing_ok=True)
        if sha(path) != digest:
            raise RuntimeError("cached archive hash mismatch: " + str(path))
        return path

    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        archives = list(pool.map(download, requests))
    runtime = output / "root"
    runtime.mkdir()
    for archive in archives[:-1]:
        subprocess.run(["dpkg-deb", "-x", str(archive), str(runtime)], check=True)
    dpmi_root = output / "cwsdpmi"
    with zipfile.ZipFile(archives[-1]) as archive:
        # Preserve the publisher's licence and manual with the test executable.
        for name in ("BIN/CWSDPMI.EXE", "DOC/CWSDPMI/COPYING.CWS", "DOC/CWSDPMI/CWSDPMI.DOC"):
            destination = dpmi_root / name
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(archive.read(name))
    dosbox = runtime / "usr/bin/dosbox-x"
    cwsdpmi = dpmi_root / "BIN/CWSDPMI.EXE"
    if sha(cwsdpmi) != CWS_BINARY_SHA256:
        raise RuntimeError("CWSDPMI executable hash mismatch")
    library_path = str(runtime / "usr/lib/x86_64-linux-gnu") + ":" + str(runtime / "lib/x86_64-linux-gnu")
    env = dict(os.environ, LD_LIBRARY_PATH=library_path, SDL_VIDEODRIVER="dummy", SDL_AUDIODRIVER="dummy")
    linked = subprocess.run(["ldd", str(dosbox)], env=env, capture_output=True, text=True, timeout=15)
    if linked.returncode or "not found" in linked.stdout:
        raise RuntimeError("DOSBox-X host libraries are missing; install --apt-dependencies:\n" + linked.stdout + linked.stderr)
    version = subprocess.run([str(dosbox), "-version"], env=env, capture_output=True, text=True, timeout=15)
    # This release exits 1 after successfully printing -version.
    if version.returncode not in (0, 1) or "DOSBox-X version 2025.02.01 SDL2" not in version.stdout + version.stderr:
        raise RuntimeError("pinned DOSBox-X did not start: " + version.stdout + version.stderr)
    smoke = output / "smoke"
    smoke.mkdir()
    started = subprocess.run([str(dosbox), "-fastlaunch", "-c", "mount c " + str(smoke),
                              "-c", "c:", "-c", "echo DOS-DEPENDENCIES-OK > READY.TXT",
                              "-c", "exit"], env=env, capture_output=True, timeout=15)
    ready = smoke / "READY.TXT"
    if started.returncode or not ready.is_file() or ready.read_bytes() != b"DOS-DEPENDENCIES-OK\r\n":
        raise RuntimeError("pinned DOSBox-X failed its headless DOS execution probe")
    linked_files = [Path(p) for p in re.findall(r"=> (/\S+)", linked.stdout)]
    receipt = {"schemaVersion": 1, "manifestSha256": sha(MANIFEST),
               "archives": {str(p.name): sha(p) for p in archives},
               "dosboxSha256": sha(dosbox), "cwsdpmiSha256": sha(cwsdpmi),
               "version": version.stdout + version.stderr, "versionExitCode": version.returncode,
               "headlessDosProbe": {"exitCode": started.returncode, "outputHex": ready.read_bytes().hex()},
               "hostSharedLibrarySha256": {str(p): sha(p) for p in linked_files},
               "ldd": linked.stdout}
    (output / "provisioning.json").write_text(json.dumps(receipt, indent=2) + "\n")
    lines = ["# External DOS test dependencies; source this file before the gate.",
             "export ACK_DOSBOX=" + shlex.quote(str(dosbox)),
             "export ACK_CWSDPMI=" + shlex.quote(str(cwsdpmi)),
             "export LD_LIBRARY_PATH=" + shlex.quote(library_path) + '${LD_LIBRARY_PATH:+:"$LD_LIBRARY_PATH"}',
             "export SDL_VIDEODRIVER=dummy", "export SDL_AUDIODRIVER=dummy"]
    (output / "env.sh").write_text("\n".join(lines) + "\n")
    print("DOS regression dependencies verified: " + str(output / "env.sh"))


if __name__ == "__main__":
    main()
