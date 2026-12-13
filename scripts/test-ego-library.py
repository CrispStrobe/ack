#!/usr/bin/env python3
"""Check real compact libraries through the installed EGO pipeline on full EM.

No build is performed. An optional older SDK reproduces the former malformed
archive acceptance and MES-string hang, and compares all preserved images.
"""

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import signal
import struct
import subprocess


ROOT = Path(__file__).resolve().parents[1]
MODELS = ("em22", "em24", "em44")
LEVELS = (2, 6)
MALFORMED = ("short-header", "negative-size", "short-payload", "unterminated-message")


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(argv, directory, stage, *, data=None, timeout=30):
    """A refused/hung compiler must not leave its optimizer child running."""
    command = [str(arg) for arg in argv]
    with subprocess.Popen(command, cwd=directory,
                          env=dict(os.environ, ACKDIR=str(stage)),
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE, start_new_session=os.name == "posix") as proc:
        timed_out = False
        try:
            stdout, stderr = proc.communicate(data, timeout=timeout)
        except subprocess.TimeoutExpired:
            timed_out = True
            if os.name == "posix":
                os.killpg(proc.pid, signal.SIGKILL)
            else:
                proc.kill()
            stdout, stderr = proc.communicate(timeout=5)
    return {"status": proc.returncode, "stdout": stdout.decode("utf-8", "replace"),
            "stderr": stderr.decode("utf-8", "replace"), "timedOut": timed_out}, stdout


def require(result, output=None):
    if result["status"] or result["timedOut"] or result["stderr"]:
        raise ValueError(f"unexpected command failure: {result}")
    if output is not None and result["stdout"] != output:
        raise ValueError(f"wrong output: {result}")


def archive_member(name, content, *, size=None):
    size = len(content) if size is None else size
    # Archive longs put their high 16-bit word first. A signed date is valid.
    header = struct.pack("<14sHHBBHHH", name.encode(), 65535, 65535, 0, 0,
                         0o644, size >> 16 & 65535, size & 65535)
    return header + content + (b"\0" if len(content) % 2 else b"")


def archive(members):
    return struct.pack("<H", 0o177545) + b"".join(archive_member(*item) for item in members)


def source_record(stage):
    path = stage / "SOURCE.json"
    return json.loads(path.read_bytes()) if path.is_file() else None


def check_stage(stage, output, old=False):
    ack, interpreter = stage / "bin/ack", stage / "lib/ack/em_int"
    tools = ("bin/ack", "lib/ack/ego/ic", "lib/ack/em_int", "lib/ack/em_encode",
             "lib/ack/em_opt", "lib/ack/em_opt2")
    report = {"source": source_record(stage),
              "tools": {name: sha(stage / name) for name in tools},
              "smoke": [], "archives": []}

    def build(directory, model, level, source, libraries):
        image = directory / "program.out"
        image.unlink(missing_ok=True)
        result, _ = run([ack, "-m" + model, "-O" + str(level), source,
                         *libraries, "-o", image.name], directory, stage,
                        timeout=2 if old and "metadata.ma" in libraries else 30)
        row = {"build": result}
        if result["status"] == 0:
            execution, _ = run([interpreter, image.name], directory, stage)
            row.update(run=execution, imageSha256=sha(image), imageBytes=image.stat().st_size)
        return row

    for model in MODELS:
        for level in LEVELS:
            for suffix in ("c", "p", "mod", "bas"):
                directory = output / f"{model}-O{level}-{suffix}"
                directory.mkdir(parents=True)
                source = ROOT / "examples/brickwright" / ("smoke." + suffix)
                shutil.copyfile(source, directory / source.name)
                row = {"model": model, "optimization": level, "language": suffix,
                       "sourceSha256": sha(source),
                       **build(directory, model, level, source.name, [])}
                require(row["build"])
                require(row["run"], "ACK smoke ok\n")
                report["smoke"].append(row)

        directory = output / (model + "-archives")
        directory.mkdir()
        members = []
        for name, value in (("drop0", 13), ("selected0", 40), ("drop00", 17), ("selected00", 44)):
            # Keep the source name fixed: changing both it and the symbol
            # name would add four bytes and accidentally keep every member odd.
            source = directory / "unit.c"
            source.write_text(f"int {name}(void) {{ return {value}; }}\n", encoding="ascii")
            result, _ = run([ack, "-m" + model, "-O1", "-LIB", "-c", source.name,
                             "-o", name + ".m"], directory, stage)
            require(result)
            members.append((name + ".m", (directory / (name + ".m")).read_bytes()))
        if {len(data) % 2 for _, data in members} != {0, 1}:
            raise ValueError("library fixtures must contain both odd and even members")
        (directory / "main.c").write_text(
            '#include <stdio.h>\nint selected0(void); int selected00(void);\n'
            'int main(void) { printf("archive %d\\n", selected0()+selected00()); return 0; }\n')
        (directory / "simple.c").write_text(
            '#include <stdio.h>\nint main(void) { puts("simple"); return 0; }\n')
        word, pointer = model[-2:]
        result, prefix = run([stage / "lib/ack/em_encode"], directory, stage,
                             data=f" mes 2,{word},{pointer}\n mes 4,0,'archive-prefix.c'\n".encode())
        require(result)
        prefixed = [(name, data[:2] + prefix[2:] + data[2:]) if index < 2 else (name, data)
                    for index, (name, data) in enumerate(members)]
        raw = archive(members)
        odd = next(item for item in members if len(item[1]) % 2)
        files = {
            "valid.ma": raw,
            "unpadded.ma": archive([odd])[:-1],
            "first.ma": archive(members[:2]), "second.ma": archive(members[2:]),
            "metadata.ma": archive(prefixed),
            "short-header.ma": raw + b"X",
            "negative-size.ma": struct.pack("<H", 0o177545) + archive_member(*members[0], size=-1),
            "short-payload.ma": struct.pack("<H", 0o177545)
                                + archive_member(*members[0], size=len(members[0][1]) + 10),
            "unterminated-message.ma": archive([("bad.m", prefix[:-1])]),
        }
        for name, data in files.items():
            (directory / name).write_bytes(data)
        cases = [("valid", "main.c", ["valid.ma"], "archive 84\n"),
                 ("unpadded", "simple.c", ["unpadded.ma"], "simple\n"),
                 ("two-archives", "main.c", ["first.ma", "second.ma"], "archive 84\n"),
                 ("metadata", "main.c", ["metadata.ma"], "archive 84\n")]
        cases += [(name, "main.c" if name == "short-header" else "simple.c",
                   [name + ".ma"], "") for name in MALFORMED]
        for label, source, libraries, expected in cases:
            # One old-hang witness is sufficient; do not spend a deadline on
            # every model. The candidate must run all six metadata cells.
            if old and (label == "unterminated-message"
                        or label == "metadata" and model != "em44"):
                continue
            for level in LEVELS:
                if old and label == "metadata" and level != 2:
                    continue
                row = {"model": model, "optimization": level, "case": label,
                       "libraries": {name: sha(directory / name) for name in libraries},
                       **build(directory, model, level, source, libraries)}
                if old and label == "metadata":
                    if not row["build"]["timedOut"]:
                        raise ValueError("baseline no longer reproduces the MES-string hang")
                elif not old and label in MALFORMED:
                    diagnostic = {"short-header": "truncated archive header",
                                  "negative-size": "negative archive member size",
                                  "short-payload": "truncated archive member",
                                  "unterminated-message": "unterminated archive message"}[label]
                    if (row["build"]["status"] != 1 or row["build"]["timedOut"]
                            or diagnostic not in row["build"]["stderr"]):
                        raise ValueError(f"missing deterministic refusal: {row}")
                else:
                    require(row["build"])
                    if old and label in MALFORMED:
                        expected = "archive 84\n" if label == "short-header" else "simple\n"
                    require(row["run"], expected)
                report["archives"].append(row)
        result, _ = run([stage / "lib/ack/ego/ic", "pdump", "ddump", "unused3", "unused4",
                         "pfile", "dfile", "lfile", "bfile", "first.ma"], directory, stage)
        if old:
            if not result["status"] or "wrong archive magic number" not in result["stderr"]:
                raise ValueError("baseline no longer reproduces archive-first failure")
        else:
            require(result)
        report["archives"].append({"model": model, "case": "archive-first", "build": result})
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--staging", type=Path, required=True)
    parser.add_argument("--baseline-staging", type=Path)
    parser.add_argument("--output", type=Path, default=ROOT / ".obj/ego-library")
    args = parser.parse_args()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    report = {"schemaVersion": 1, "status": "running", "scriptSha256": sha(Path(__file__)),
              "sourceFiles": {name: sha(ROOT / name) for name in
                              ("util/ego/ic/ic_lib.c", "util/ego/ic/ic_io.c")}}
    try:
        report["candidate"] = check_stage(args.staging.resolve(), output / "candidate")
        if args.baseline_staging:
            before = check_stage(args.baseline_staging.resolve(), output / "baseline", old=True)
            report["baseline"] = before
            key = lambda row: (row["model"], row.get("optimization"), row.get("case", row.get("language")))
            report["identicalImages"] = 0
            for section in ("smoke", "archives"):
                rows = {key(row): row for row in before[section]}
                for row in report["candidate"][section]:
                    old = rows.get(key(row))
                    if old and "imageSha256" in old and "imageSha256" in row:
                        if row["imageSha256"] != old["imageSha256"]:
                            raise ValueError(f"preserved image changed: {key(row)}")
                        report["identicalImages"] += 1
        report["status"] = "passed"
    except Exception as error:
        report.update(status="failed", error=str(error))
        raise
    finally:
        (output / "summary.json").write_text(json.dumps(report, indent=2) + "\n")
    candidate = report["candidate"]
    print(f"24 four-language executions, 24 valid-library executions, "
          f"24 malformed-library refusals and 3 archive-first checks passed; "
          f"{report.get('identicalImages', 0)} images compared with baseline")


if __name__ == "__main__":
    main()
