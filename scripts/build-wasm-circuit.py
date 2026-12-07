#!/usr/bin/env python3
"""Build a separate asynchronous EM interpreter for the Circuit device."""

import argparse
import importlib.util
import os
from pathlib import Path
import shutil
import sys


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--emcc", default="emcc")
    parser.add_argument("--jobs", type=int, default=4)
    args = parser.parse_args()
    if args.jobs < 1 or args.jobs > 64:
        parser.error("--jobs must be between 1 and 64")
    emcc = shutil.which(args.emcc)
    make = shutil.which("gmake") or shutil.which("make")
    if not emcc or not make:
        parser.error("Emscripten and GNU Make 4 are required")

    source = Path(__file__).resolve().parents[1]
    os.chdir(source)
    spec = importlib.util.spec_from_file_location("build_wasm", source / "scripts/build-wasm.py")
    build = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(build)
    build.NATIVE = Path(".obj/circuit-native")
    build.OBJECTS = Path(".obj/circuit-wasm/objects")
    output = Path(".obj/circuit-wasm/runtime")
    for path in (build.NATIVE, output):
        path.mkdir(parents=True, exist_ok=True)
    (build.NATIVE / "Makefile").write_text(Path("Makefile").read_text().replace(
        "PLATS = all\n", "PLATS = em22 em44\n", 1))
    build.run([make, "-f", str(build.NATIVE / "Makefile"), "+em-interpreter",
               "OBJ=" + str(build.NATIVE), "NINJA=ninja -j" + str(args.jobs),
               "AB_SANDBOX=no", "PYTHON=" + sys.executable,
               "PREFIX=" + str(source / build.NATIVE / "staging")])

    stages = {"stage-em-circuit": ("/ack/lib/ack/em_int", "util/int/+int/int")}
    recipes = build.dependency_closure(build.read_recipes(), stages)
    for kind, argv in recipes.values():
        if kind == "cc" and "-c" in argv:
            argv.append("-DACK_CIRCUIT_HOST")
    build.LINK_FLAGS = [flag for flag in build.LINK_FLAGS
                        if not flag.startswith("-sEXPORTED_RUNTIME_METHODS=")]
    build.LINK_FLAGS += ["-sASYNCIFY=1", "-sASYNCIFY_STACK_SIZE=65536",
                         "-sEXPORTED_RUNTIME_METHODS=FS,ENV,ccall"]
    build.rebuild_stages(recipes, stages, str(Path(emcc).resolve()), output, args.jobs)


if __name__ == "__main__":
    main()
