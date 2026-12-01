#!/usr/bin/env python3
"""Build the i51/z80bench WebAssembly compiler package (I51-PLAN M5.4).

Same architecture as the CP/M package built by build-wasm.py, whose helpers
this script reuses: the native ACK build is the authority for sources,
generated tables and the target runtime libraries. Every host executable the
native driver runs for the selected platforms (found with `ack -v`: the four
front ends, cpp, em_opt, the i51 `be` or the z80 `ncg`/`top`, the platform
`as`, em_led and aslod) is recompiled from that build's own ninja recipes and
linked as one Emscripten module each. The driver itself runs as a module too;
its `sys_system()` hands each child process to the JavaScript host
(wasm/i51/ack-i51.mjs), so the pipeline is the one the platform descr files
select, not a JavaScript copy of it.

Output (default .obj/wasm-i51/package):
    manifest.json        modules, stage map, platforms, sizes
    *.mjs / *.wasm       driver and stage modules
    fs-common.json       descr/fe, ANSI C and Modula-2 headers
    fs-<plat>.json       descr/<plat>, boot.o, runtime libraries, headers
    ack-i51.mjs          compile() API (Node and browser)
    worker.mjs           runs compile() in a Web Worker
    index.html, blink.c  demo page
"""

import argparse
import base64
import gzip
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("build_wasm", HERE / "build-wasm.py")
bw = importlib.util.module_from_spec(_spec)
sys.path.insert(0, str(HERE))
_spec.loader.exec_module(bw)

PLATFORMS = ["stc12", "stc15", "stc15w", "stc89", "mcs51", "z80bench"]
I51 = PLATFORMS[:5]
NATIVE = Path(".obj/wasm-i51/native")
OBJECTS = Path(".obj/wasm-i51/objects")

# module name -> (native link output, [virtual program paths the driver runs])
STAGES = {
    "ack-driver": ("util/ack/+ack/ack", ["/ack/bin/ack"]),
    "stage-cpp": ("lang/cem/cpp.ansi/+cpp.ansi/cpp.ansi", ["/ack/lib/ack/cpp.ansi"]),
    "stage-cem": ("lang/cem/cemcom.ansi/+cemcom/cemcom", ["/ack/lib/ack/em_cemcom.ansi"]),
    "stage-pc": ("lang/pc/comp/+em_pc/em_pc", ["/ack/lib/ack/em_pc"]),
    "stage-m2": ("lang/m2/comp/+em_m2/em_m2", ["/ack/lib/ack/em_m2"]),
    "stage-basic": ("lang/basic/src/+em_bem/em_bem", ["/ack/lib/ack/em_bem"]),
    "stage-opt": ("util/opt/+em_opt/em_opt", ["/ack/lib/ack/em_opt"]),
    "stage-led": ("util/led/+led/led", ["/ack/lib/ack/em_led"]),
    "stage-aslod": ("util/amisc/+aslod/aslod", ["/ack/bin/aslod"]),
    # One i51 code generator serves all five platforms (the native build
    # installs the same binary under each lib/ack/<plat>/be).
    "stage-i51-be": ("mach/i51/+be/be", ["/ack/lib/ack/%s/be" % p for p in I51]),
    "stage-z80bench-ncg": ("plat/z80bench/+ncg/ncg", ["/ack/lib/ack/z80bench/ncg"]),
    "stage-z80bench-top": ("plat/z80bench/+top/top", ["/ack/lib/ack/z80bench/top"]),
}
for _p in PLATFORMS:
    STAGES["stage-%s-as" % _p] = ("plat/%s/+as/as" % _p, ["/ack/lib/ack/%s/as" % _p])


# mach/i51/be/ra.h diverts its output by assigning to `stdout` (glibc allows
# that; musl declares `FILE *const stdout`). Rather than touching the code
# generator, the Wasm build of be.c alone gets this forced include: `stdout`
# becomes an assignable FILE* that starts as the real stdout, and printf goes
# through it, which is what the assignment achieves under glibc.
BE_STDOUT_SHIM = """#include <stdio.h>
static FILE* ack_wasm_be_stdout;
__attribute__((constructor)) static void ack_wasm_be_stdout_init(void)
{
	ack_wasm_be_stdout = stdout;
}
#define stdout ack_wasm_be_stdout
#define printf(...) fprintf(stdout, __VA_ARGS__)
"""


def native_build(source, jobs):
    NATIVE.mkdir(parents=True, exist_ok=True)
    makefile, count = re.subn(r"^PLATS = all$", "PLATS = " + " ".join(PLATFORMS),
                              Path("Makefile").read_text(), flags=re.MULTILINE)
    if count != 1:
        raise RuntimeError("ACK platform build definition changed; review build-wasm-i51.py")
    (NATIVE / "Makefile").write_text(makefile)
    temporary = source / ".obj/wasm-i51/tmp"
    temporary.mkdir(parents=True, exist_ok=True)
    env = os.environ | {"TMP": str(temporary), "TMPDIR": str(temporary)}
    lua = shutil.which("lua") or shutil.which("lua5.4") or shutil.which("lua5.3")
    if not lua:
        raise RuntimeError("missing native dependency: lua")
    command = ["make", "-f", str(NATIVE / "Makefile"), "OBJ=" + str(NATIVE),
               "DEFAULT_PLATFORM=stc12", "PREFIX=" + str(source / NATIVE / "staging"),
               "LUA=" + lua, "PYTHON=" + sys.executable,
               "NINJA=ninja -j" + str(jobs), "AB_SANDBOX=no", "+compiler"]
    bw.run(command, env=env)
    return command


def bundle(staging, relatives):
    files, inventory = [], []
    for relative in sorted(set(relatives)):
        data = (staging / relative).read_bytes()
        if relative.endswith(".a"):
            # Zero ar dates/uids so the package is reproducible; the linker
            # ignores these fields and member offsets stay unchanged.
            data = bw.canonical_archive(data)
        files.append({"path": "/ack/" + relative,
                      "data": base64.b64encode(data).decode("ascii")})
        inventory.append({"path": "/ack/" + relative, "bytes": len(data),
                          "sha256": hashlib.sha256(data).hexdigest()})
    return {"schemaVersion": 1, "files": files}, inventory


def tree(staging, prefix):
    return [p.relative_to(staging).as_posix() for p in (staging / prefix).rglob("*")
            if p.is_file()]


def package_filesystems(output):
    staging = NATIVE / "staging"
    result = {}
    common = ["share/ack/descr/fe"] + tree(staging, "share/ack/include/ansi") \
        + tree(staging, "share/ack/include/modula2")
    data, inv = bundle(staging, common)
    bw.write_json(output / "fs-common.json", data)
    result["common"] = {"file": "fs-common.json", "inventory": inv}
    for plat in PLATFORMS:
        files = ["share/ack/descr/" + plat] + tree(staging, "share/ack/" + plat)
        data, inv = bundle(staging, files)
        bw.write_json(output / ("fs-%s.json" % plat), data)
        result[plat] = {"file": "fs-%s.json" % plat, "inventory": inv}
    return result


def sizes(output):
    table = {}
    for path in sorted(output.iterdir()):
        if path.suffix in (".wasm", ".mjs", ".json", ".html") and path.name != "manifest.json":
            raw = path.read_bytes()
            table[path.name] = {"bytes": len(raw),
                                "gzip": len(gzip.compress(raw, 9, mtime=0)),
                                "sha256": hashlib.sha256(raw).hexdigest()}
    return table


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--jobs", type=int, default=min(4, os.cpu_count() or 1))
    parser.add_argument("--emcc", default="emcc")
    parser.add_argument("--output", type=Path, default=Path(".obj/wasm-i51/package"))
    parser.add_argument("--skip-native", action="store_true",
                        help="reuse an existing native build in .obj/wasm-i51/native")
    args = parser.parse_args()
    source = HERE.parent
    os.chdir(source)
    if not re.fullmatch(r"[A-Za-z0-9_./-]+", str(source)):
        parser.error("ACK's build requires a source path without spaces/metacharacters")
    emcc = shutil.which(args.emcc)
    if not emcc:
        parser.error("activate an Emscripten SDK (emsdk_env.sh) first")
    emcc = str(Path(emcc).resolve())
    banner = [line for line in bw.run([emcc, "--version"], capture=True).stdout.splitlines()
              if line.startswith("emcc (Emscripten ")]
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    (output / "manifest.json").unlink(missing_ok=True)

    native_command = None if args.skip_native else native_build(source, args.jobs)
    # build-wasm.py's recipe reader and compiler use its module globals.
    bw.NATIVE, bw.OBJECTS = NATIVE, OBJECTS
    # Same link flags as the CP/M package. ENVIRONMENT stays web,worker: the
    # node variant awaits an import at startup, which would make module
    # initialization asynchronous; the web glue runs in Node as well because
    # ack-i51.mjs supplies the Wasm bytes and all I/O callbacks.
    bw.STAGES = {name: (paths[0], native) for name, (native, paths) in STAGES.items()}
    recipes = bw.dependency_closure(bw.read_recipes())
    shim = source / ".obj/wasm-i51/be-stdout-shim.h"
    shim.write_text(BE_STDOUT_SHIM)
    for output_path, (kind, argv) in recipes.items():
        if kind == "cc" and "-c" in argv and "/mach/i51/+be/" in output_path:
            argv += ["-include", str(shim)]
    commands = bw.rebuild_stages(recipes, emcc, output, args.jobs)
    filesystems = package_filesystems(output)
    for name in ("ack-i51.mjs", "worker.mjs", "index.html"):
        shutil.copyfile(source / "wasm/i51" / name, output / name)
    shutil.copyfile(source / "mach/i51/examples/blink.c", output / "blink.c")
    shutil.copyfile(source / "Copyright", output / "ACK-Copyright.txt")
    shutil.copyfile(Path(emcc).parent / "LICENSE", output / "Emscripten-LICENSE.txt")

    stages = {}
    for name, (_, paths) in STAGES.items():
        if name == "ack-driver":
            continue
        for virtual in paths:
            stages[virtual] = {"module": name + ".mjs", "wasm": name + ".wasm"}
    manifest = {
        "schemaVersion": 1,
        "kind": "ack-wasm-i51",
        "driver": {"module": "ack-driver.mjs", "wasm": "ack-driver.wasm"},
        "stages": stages,
        "platforms": PLATFORMS,
        "languages": ["c", "pascal", "modula2", "basic"],
        "filesystems": {k: v["file"] for k, v in filesystems.items()},
        "native": {"ackSha256": bw.sha256(NATIVE / "staging/bin/ack")},
        "toolchain": {"emcc": banner[0] if banner else "unknown"},
        "sizes": sizes(output),
    }
    bw.write_json(output / "manifest.json", manifest)
    bw.write_json(source / ".obj/wasm-i51/build-receipt.json", {
        "nativeCommand": native_command, "wasmCommands": commands,
        "linkFlags": bw.LINK_FLAGS,
        "filesystemInventory": {k: v["inventory"] for k, v in filesystems.items()},
    })
    total = sum(v["bytes"] for v in manifest["sizes"].values())
    total_gz = sum(v["gzip"] for v in manifest["sizes"].values())
    print("Built i51 Wasm package: %s (%d bytes, %d gzip)" % (output, total, total_gz))


if __name__ == "__main__":
    main()
