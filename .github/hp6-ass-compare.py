"""Compare em_ass results from one native host against the reviewed fixture set."""

import argparse
import hashlib
import json
from pathlib import Path
import re
import runpy
import subprocess
import tempfile


def diagnostics(data):
    text = data.decode("ascii").replace("\r\n", "\n").strip()
    return re.sub(r"^[^\n]*?(?=file input\.em:|line \d+:)", "", text, flags=re.M)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ass", required=True, type=Path)
    parser.add_argument("--long-bits", required=True, type=int, choices=(32, 64))
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--expect")
    args = parser.parse_args()
    ass = args.ass.resolve(strict=True)
    suite = runpy.run_path("scripts/test-compact-reader.py")
    results = []
    wide_count = 0
    with tempfile.TemporaryDirectory() as work:
        source = Path(work) / "input.em"
        destination = source.with_suffix(".out")
        if args.long_bits == 64:
            suite["check_assembler"](ass, source)
        for word in (2, 4):
            cases = [
                (f"decimal {index}", data, wide)
                for index, (data, wide, _, _) in enumerate(suite["assembler_cases"](word))
            ]
            cases.extend((name, data, False) for name, data, _, _ in suite["assembler_bss_cases"](word))
            for name, data, wide in cases:
                source.write_bytes(data)
                destination.unlink(missing_ok=True)
                options = ["--wide"] if wide else []
                result = subprocess.run(
                    [ass, *options, "-o", destination.name, source.name],
                    cwd=work, capture_output=True, timeout=15,
                )
                image = destination.read_bytes().hex() if destination.exists() else None
                error = diagnostics(result.stderr)
                assert result.returncode in (0, 1) and not result.stdout, (name, result)
                assert (result.returncode == 0) == (image is not None), (name, result, image)
                if wide:
                    if args.long_bits == 32:
                        assert result.returncode == 1 and "requires a host with 64-bit long" in error, result
                    wide_count += 1
                else:
                    results.append([word, name, data.hex(), result.returncode, image, error])
    payload = (json.dumps(results, separators=(",", ":")) + "\n").encode("ascii")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_bytes(payload)
    digest = hashlib.sha256(payload).hexdigest()
    print(f"{len(results)} narrow assembler cases, {wide_count} EM44W observations")
    print(f"{digest}  {args.output}")
    if args.expect:
        assert digest == args.expect, (digest, args.expect)


if __name__ == "__main__":
    main()
