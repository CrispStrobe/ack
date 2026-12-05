#!/usr/bin/env python3
"""Check integrity, provenance and repeatability on a real compiler package."""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import warnings
import zipfile


BUILDER = Path(__file__).resolve().parents[2] / "scripts/package-wasm-em-runner.py"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--package", type=Path, required=True, help="built general or external-EM SDK ZIP")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as directory:
        work = Path(directory)
        output = work / "runner.zip"
        modified = work / "modified.zip"

        def run(package, *extra, rejection=None):
            result = subprocess.run([sys.executable, str(BUILDER), "--package", str(package),
                                     "--output", str(output), *extra], capture_output=True, text=True)
            if rejection is None:
                if result.returncode:
                    raise AssertionError(result.stderr)
            else:
                if result.returncode == 0 or rejection not in result.stderr:
                    raise AssertionError(f"expected refusal containing {rejection!r}: {result.stderr}")
                if output.read_bytes() != baseline:
                    raise AssertionError("a refused input modified the previously packaged runner")

        expected = digest(args.package.read_bytes())
        run(args.package, "--package-sha256", expected)
        baseline = output.read_bytes()
        run(args.package)
        if output.read_bytes() != baseline:
            raise AssertionError("repacking the identical SDK changed runner archive bytes")
        with zipfile.ZipFile(output) as runner, zipfile.ZipFile(args.package) as parent:
            descriptor = json.loads(runner.read("manifest.json"))
            if (descriptor["parentArchiveSha256"] != expected
                    or descriptor["parentManifestSha256"] != digest(parent.read("manifest.json"))):
                raise AssertionError("runner does not identify the exact SDK and its manifest")
            for item in descriptor["files"]:
                data = runner.read(item["path"])
                if (data != parent.read(item["path"]) or len(data) != item["bytes"]
                        or digest(data) != item["sha256"]):
                    raise AssertionError(f"derived runner payload differs: {item['path']}")

        run(args.package, "--package-sha256", "0" * 64, rejection="--package-sha256")
        # Rewrite the actual parent for each control. ZIP_STORED avoids recompressing
        # a large unrelated compiler for every refusal and leaves its members intact.
        with zipfile.ZipFile(args.package) as parent:
            def mutate(replacements=None, omit=None, duplicate=None, **source_update):
                replacements = dict(replacements or {})
                if source_update:
                    manifest = json.loads(parent.read("manifest.json"))
                    manifest["source"].update(source_update)
                    replacements["manifest.json"] = json.dumps(manifest).encode()
                with zipfile.ZipFile(modified, "w") as archive:
                    for name in parent.namelist():
                        if name != omit:
                            data = replacements[name] if name in replacements else parent.read(name)
                            archive.writestr(name, data)
                    if duplicate:
                        with warnings.catch_warnings():
                            warnings.simplefilter("ignore", UserWarning)
                            archive.writestr(duplicate, parent.read(duplicate))

            for name in ("em-runtime.mjs", "ack-driver.mjs"):
                data = parent.read(name)
                mutate({name: bytes([data[0] ^ 1]) + data[1:]})
                run(modified, rejection=f"SDK SHA-256 mismatch: {name}")
            mutate(omit="stage-em-int.wasm")
            run(modified, rejection="stage-em-int.wasm")
            mutate(duplicate="em.mjs")
            run(modified, rejection="unique flat names")
            # An internally consistent digest cannot promote an incompatible API.
            name = "em.mjs"
            data = parent.read(name) + b"\n// changed adapter\n"
            manifest = json.loads(parent.read("manifest.json"))
            entry = next(item for item in manifest["files"] if item["path"] == name)
            entry.update(bytes=len(data), sha256=digest(data))
            mutate({name: data, "manifest.json": json.dumps(manifest).encode()})
            run(modified, rejection="unsupported SDK public EM adapter")
            for change in ({"dirty": True}, {"changedPaths": [" M wasm/em.mjs"]},
                           {"repository": "https://github.com/example/ack"}):
                mutate(**change)
                run(modified, rejection="clean CrispStrobe/ack source receipt")
    print("Standalone EM runner verified parent and member hashes, repeatable packaging, "
          "nine refusal cases and preservation of the previous result.")


if __name__ == "__main__":
    main()
