#!/usr/bin/env python3
"""Build the bounded multi-language, multi-platform WebAssembly compiler package.

The native ACK build remains the authority for stage sources, generated tables,
headers, and target libraries. This script recompiles the dependency closure of
the selected host executables from that build's recipes; it does not copy
or reimplement the driver's stage-selection rules.
"""

import argparse
import base64
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import sys
import zipfile

from brickwright_provenance import BUILD_PRODUCTS, sha256, source_metadata, staged_inventory
from target_data_model import descriptor_data_model, maintained_platforms, verify_data_model


EMSCRIPTEN_VERSION = "4.0.23"
EMSCRIPTEN_RELEASE = "aaa43392544d695232b70eda706d751f18980c2a"
EMSCRIPTEN_COMPILER_COMMIT = "7a5d93b50f6a3a35e85a0d2fc9e667b8498e6aed"
NATIVE = Path(".obj/wasm/native")
OBJECTS = Path(".obj/wasm/objects")
WEB_ASSETS = {name: "wasm/" + name for name in (
    "ack.mjs", "runtime.mjs", "worker.mjs", "offline.mjs",
    "cpm.mjs", "cpm-worker.mjs", "cpm-runtime.mjs",
    "em.mjs", "em-worker.mjs", "em-runtime.mjs",
    "offline-worker.js", "index.html", "editor.mjs")}
WEB_ASSETS.update({
    "ack-i51.mjs": "wasm/i51/ack-i51.mjs",
    "i51-worker.mjs": "wasm/i51/worker.mjs",
    "i51.html": "wasm/i51/index.html",
    "i51-blink.c": "mach/i51/examples/blink.c",
    "pascal-debug-map.mjs": "examples/brickwright/pascal-debug-map.mjs",
})
COMMON_STAGES = {
    "ack-driver": ("/ack/bin/ack", "util/ack/+ack/ack"),
    "stage-cpp": ("/ack/lib/ack/cpp.ansi", "lang/cem/cpp.ansi/+cpp.ansi/cpp.ansi"),
    "stage-cem": ("/ack/lib/ack/em_cemcom.ansi", "lang/cem/cemcom.ansi/+cemcom/cemcom"),
    "stage-pc": ("/ack/lib/ack/em_pc", "lang/pc/comp/+em_pc/em_pc"),
    "stage-m2": ("/ack/lib/ack/em_m2", "lang/m2/comp/+em_m2/em_m2"),
    "stage-basic": ("/ack/lib/ack/em_bem", "lang/basic/src/+em_bem/em_bem"),
    "stage-opt": ("/ack/lib/ack/em_opt", "util/opt/+em_opt/em_opt"),
}
LINK_FLAGS = [
    "-O2", "-g0", "-sMODULARIZE=1", "-sEXPORT_ES6=1",
    "-sWASM_ASYNC_COMPILATION=0", "-sENVIRONMENT=web,worker",
    "-sEXIT_RUNTIME=1", "-sINVOKE_RUN=0", "-sALLOW_MEMORY_GROWTH=1",
    "-sINITIAL_MEMORY=16777216", "-sMAXIMUM_MEMORY=134217728",
    "-sSTACK_SIZE=4194304", "-sEXPORTED_RUNTIME_METHODS=FS,PROXYFS,callMain,ENV",
    "-lproxyfs.js",
]
RUNNER_LINK_FLAGS = [
    "-O2", "-g0", "-sMODULARIZE=1", "-sEXPORT_ES6=1",
    "-sWASM_ASYNC_COMPILATION=0", "-sENVIRONMENT=web,worker",
    "-sEXIT_RUNTIME=1", "-sINVOKE_RUN=0", "-sALLOW_MEMORY_GROWTH=1",
    "-sINITIAL_MEMORY=16777216", "-sMAXIMUM_MEMORY=67108864",
    "-sSTACK_SIZE=1048576", "-sEXPORTED_RUNTIME_METHODS=FS,callMain",
    "-sEXPORTED_FUNCTIONS=_main,_cpm_set_step_limit,_cpm_get_steps,_cpm_limit_hit,_cpm_request_stop",
]


def run(command, *, env=None, capture=False):
    return subprocess.run(command, check=True, env=env,
                          stdout=subprocess.PIPE if capture else None,
                          stderr=subprocess.STDOUT if capture else None,
                          text=capture)


def write_json(path, value):
    path.write_text(json.dumps(value, sort_keys=True, indent=2) + "\n")


def emscripten_version(output):
    # A fresh SDK can print sanity-check diagnostics before its version banner.
    # run(capture=True) deliberately retains both stdout and stderr.
    banners = [line for line in output.splitlines()
               if line.startswith("emcc (Emscripten ")]
    if len(banners) != 1:
        raise ValueError("expected one Emscripten emcc version banner; found "
                         + str(len(banners)))
    version = banners[0]
    if not re.search(r"\b" + re.escape(EMSCRIPTEN_VERSION) + r"(?:-git)?(?:\s|$)", version):
        raise ValueError("expected Emscripten " + EMSCRIPTEN_VERSION + "; found " + version)
    if EMSCRIPTEN_COMPILER_COMMIT not in version:
        raise ValueError("expected the pinned emsdk compiler source revision "
                         + EMSCRIPTEN_COMPILER_COMMIT)
    return version


def package_archive(output, external_only=False):
    archive = output.parent / ("ack-external-em-wasm.zip" if external_only else "ack-wasm.zip")
    with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED,
                         compresslevel=9) as zipped:
        for path in sorted(output.iterdir()):
            if not path.is_file():
                raise RuntimeError("unexpected non-file in compiler package: " + str(path))
            entry = zipfile.ZipInfo(path.name, date_time=(1980, 1, 1, 0, 0, 0))
            entry.create_system = 3
            entry.external_attr = 0o100644 << 16
            entry.compress_type = zipfile.ZIP_DEFLATED
            zipped.writestr(entry, path.read_bytes(), compresslevel=9)
    # Keep the original downloadable name usable by existing CP/M consumers.
    # The manifest, rather than the legacy filename, defines the package scope.
    if not external_only:
        shutil.copyfile(archive, output.parent / "ack-wasm-cpm.zip")
    return archive


def clear_generated_package(output):
    # Do not silently erase unrelated files when --output names an existing
    # directory. Also recognize incomplete builds without a success manifest.
    fixed = {"manifest.json", "filesystem.json", "ack.mjs", "runtime.mjs",
             "worker.mjs", "offline.mjs", "cpm.mjs", "cpm-worker.mjs",
             "cpm-runtime.mjs", "offline-worker.js", "index.html", "editor.mjs",
             "ACK-Copyright.txt", "8080-NOTICE.txt", "Joypace-NOTICE.txt", "Emscripten-LICENSE.txt",
             "musl-COPYRIGHT.txt", "compiler-rt-LICENSE.txt", "libunwind-LICENSE.txt",
             "libcxxabi-LICENSE.txt", "Fortran-NOTICE.txt"}
    fixed.update(WEB_ASSETS)
    # Migrate a completed legacy i51 package without retaining a second
    # filesystem/manifest contract. Without its identifying manifest, keep
    # refusing unrelated files instead of guessing that user files are ours.
    try:
        legacy = json.loads((output / "manifest.json").read_text())
    except (OSError, ValueError):
        legacy = {}
    if isinstance(legacy, dict) and legacy.get("schemaVersion") == 1 and legacy.get("kind") == "ack-wasm-i51":
        fixed.update({"blink.c", "fs-common.json", *[
            "fs-" + target + ".json" for target in
            ("mcs51", "stc12", "stc15", "stc89", "stc15w", "z80bench")]})
    files = list(output.iterdir())
    for path in files:
        if (not path.is_file() or path.is_symlink()
                or not (path.name in fixed or re.fullmatch(
                    r"(?:ack-driver|cpmemu|stage-[A-Za-z0-9_.-]+)\.(?:mjs|wasm)", path.name))):
            raise ValueError("package output contains an unrelated file: " + str(path))
    for path in files:
        path.unlink()


def read_web_assets(source, external_only=False):
    if external_only:
        names = ("ack.mjs", "runtime.mjs", "worker.mjs", "cpm.mjs", "cpm-worker.mjs",
                 "cpm-runtime.mjs", "em.mjs", "em-worker.mjs", "em-runtime.mjs")
        return {name: (source / WEB_ASSETS[name]).read_bytes() for name in names}
    assets = {name: (source / relative).read_bytes() for name, relative in WEB_ASSETS.items()}
    adapter = assets["ack-i51.mjs"].decode("utf-8")
    original = "from '../ack.mjs'"
    if adapter.count(original) != 1:
        raise ValueError("i51 compatibility adapter must contain one canonical ../ack.mjs import")
    assets["ack-i51.mjs"] = adapter.replace(original, "from './ack.mjs'").encode("utf-8")
    return assets


def package_file_inventory(output):
    # The canonical manifest supplies the complete offline cache inventory,
    # including the compatibility adapter, distinct worker/demo and C source.
    return [{"path": path.name, "bytes": path.stat().st_size, "sha256": sha256(path)}
            for path in sorted(output.iterdir()) if path.is_file() and path.name != "manifest.json"]


def verify_packaged_data_models(source, targets, inventory):
    """Recheck extraction inputs and their actual exported descriptor bytes."""
    for target, detail in targets.items():
        model = detail["dataModel"]
        verify_data_model(source, target, model)
        for key, path in (("descriptor", "/ack/share/ack/descr/" + target),
                          ("frontend", "/ack/share/ack/descr/fe")):
            entries = [item for item in inventory if item.get("path") == path]
            digest = model[key]["sha256"]
            if (len(entries) != 1 or entries[0].get("sha256") != digest
                    or entries[0].get("nativeSha256") != digest):
                raise ValueError("packaged data model descriptor differs from source: " + path)


def native_tool_versions(native_command):
    lua = next(value.removeprefix("LUA=") for value in native_command if value.startswith("LUA="))
    commands = {
        "python": [sys.executable, "--version"],
        "cc": shlex.split(os.environ.get("CC", "cc")) + ["--version"],
        "hostcc": shlex.split(os.environ.get("HOSTCC", "gcc")) + ["--version"],
        "make": ["make", "--version"],
        "ninja": ["ninja", "--version"],
        "flex": ["flex", "--version"],
        "bison": ["bison", "--version"],
        "m4": [os.environ.get("M4", "m4"), "--version"],
        "lua": [lua, "-v"],
        "pkg-config": ["pkg-config", "--version"],
        "libconfig": ["pkg-config", "--modversion", "libconfig"],
    }
    return {name: run(command, capture=True).stdout.splitlines()[0]
            for name, command in commands.items()}


def load_targets(path, selection):
    catalog = json.loads(path.read_text())
    if catalog.get("schemaVersion") != 1 or catalog.get("defaultTarget") != "cpm":
        raise ValueError("unsupported Wasm target catalog")
    targets = catalog.get("targets")
    if not isinstance(targets, dict) or not targets:
        raise ValueError("Wasm target catalog must contain named targets")
    maintained = maintained_platforms(Path.cwd(), catalog)
    for name, details in targets.items():
        if not re.fullmatch(r"[a-z][a-z0-9]*", name):
            raise ValueError("invalid target identifier: " + name)
        if (not isinstance(details, dict)
                or not isinstance(details.get("label"), str)
                or not isinstance(details.get("languages"), list)
                or not details["languages"]
                or not all(isinstance(value, str) for value in details["languages"])
                or len(set(details["languages"])) != len(details["languages"])
                or not set(details["languages"]) <= {"c", "pascal", "modula2", "basic", "fortran", "occam", "algol68"}
                or details.get("optimization") != [0, 1]
                or not isinstance(details.get("extension"), str)
                or not re.fullmatch(r"\.[a-z0-9]+", details["extension"])
                or type(details.get("maxArtifactBytes")) is not int
                or not 1 <= details["maxArtifactBytes"] <= 16 * 1024 * 1024
                or details.get("runner") not in (None, "cpm", "em")):
            raise ValueError("invalid capability contract for " + name)
        if details.get("runner") == "em" and name not in ("em22", "em44"):
            raise ValueError("the full EM runner cannot execute " + name)
        if details.get("runner") == "cpm" and name != "cpm":
            raise ValueError("the CP/M runner cannot execute " + name)
    if selection == ["all"]:
        selection = sorted(targets)
    elif "all" in selection or len(set(selection)) != len(selection):
        raise ValueError("--targets must be all or distinct target identifiers")
    if not selection or any(name not in targets for name in selection):
        raise ValueError("unknown target selection; choices: " + ", ".join(sorted(targets)))
    # This is a projection of the native driver's declarations, not a second
    # authority for choosing types or compilation stages. Fail before building
    # when a descriptor introduces a layout the bounded adapter cannot describe.
    return {name: targets[name] | {
        "dataModel": descriptor_data_model(Path.cwd(), name)
    } for name in sorted(selection)}, maintained


def descriptor_programs(path, target):
    """Inventory programs without duplicating ACK's pipeline selection.

    Only the literal program names and the three path substitutions used by
    the maintained platform descriptions are needed. The native driver still
    interprets all flags, compilation stages, libraries and linker rules.
    Fail on a new substitution rather than silently omit a required tool.
    """
    text = path.read_text()
    variables = {"EM": "/ack", "PLATFORM": target}
    for key in ("LOD",):
        match = re.search(r"^var " + key + r"=(\S+)$", text, re.MULTILINE)
        if match:
            variables[key] = match.group(1)
    programs = set()
    for value in re.findall(r"^\s*program (\S+)\s*$", text, re.MULTILINE):
        for key, replacement in variables.items():
            value = value.replace("{" + key + "}", replacement)
        if (not re.fullmatch(r"/ack/(?:bin|lib/ack)/[A-Za-z0-9_./-]+", value)
                or any(part in (".", "..") for part in value.split("/"))):
            raise ValueError("unresolved platform program: " + value)
        programs.add(value)
    if not programs:
        raise ValueError("platform has no compiler programs: " + target)
    return programs


def algol_models(targets):
    """Use the driver's word/pointer model to select its real Algol image."""
    models = set()
    for target, contract in targets.items():
        if "algol68" not in contract["languages"]:
            continue
        descriptor = (Path("plat") / target / "descr").read_text()
        widths = {}
        for key in ("w", "p"):
            match = re.search(r"^var " + key + r"=([24]|\{w\})$", descriptor, re.MULTILINE)
            if not match:
                raise ValueError("unresolved Algol data model for " + target)
            value = match.group(1)
            if value == "{w}":
                value = widths.get("w")
            if value not in ("2", "4"):
                raise ValueError("unresolved Algol data model for " + target)
            widths[key] = value
        model = widths["w"] + widths["p"]
        if model not in ("24", "44"):
            raise ValueError("Algol compiler image is not restored for " + target)
        models.add(model)
    return sorted(models)


EM_ENCODE = "/ack/lib/ack/em_encode"
EXTERNAL_EM_MODELS = {
    "em22": (2, 2, ("em22", "cpm", "pc86", "msdos86")),
    "em44": (4, 4, ("em44", "linux386")),
}


def external_em_runtime_paths(targets):
    """Installed inputs for readable/compact EM with C startup and runtime."""
    paths = ["share/ack/descr/fe"]
    for target in targets:
        paths.append("share/ack/descr/" + target)
        startup = ["c-ansi.m"] if target in EXTERNAL_EM_MODELS else ["boot.o", "c-ansi.o", "libem.a"]
        for name in [*startup, "libc.a", "libsys.a", "libend.a"]:
            paths.append("share/ack/" + target + "/" + name)
    return paths


def select_targets(source, selection, external_only):
    if external_only:
        if selection is not None:
            raise ValueError("--profile external-em supplies its six qualified targets; omit --targets")
        selection = [target for _, _, targets in EXTERNAL_EM_MODELS.values() for target in targets]
    targets, all_targets = load_targets(source / "wasm/targets.json", selection or ["all"])
    if external_only:
        for detail in targets.values():
            for key in ("languageProfiles", "pascalConsoleProfile", "pascalCProviderVersion", "algolRuntimeProfile",
                        "unsupportedLanguages", "note"):
                detail.pop(key, None)
            detail["languages"] = ["em"]
    return targets, all_targets


def compiler_stages(targets, external_only=False):
    """Resolve staged executable exports back to their native link recipes."""
    exports = {}
    prefix = (NATIVE / "staging").as_posix() + "/"
    for line in (NATIVE / "build.ninja").read_text().splitlines():
        match = re.fullmatch(r"build (\S+) :rule (\S+)", line)
        if match and match.group(1).startswith(prefix):
            exports["/ack/" + match.group(1).removeprefix(prefix)] = match.group(2)

    stages = ({name: COMMON_STAGES[name] for name in ("ack-driver", "stage-opt")}
              if external_only else dict(COMMON_STAGES))
    if any("fortran" in target["languages"] for target in targets.values()):
        stages["stage-f2c"] = ("/ack/lib/ack/f2c", "lang/fortran/comp/+f2c/f2c")
    if any("occam" in target["languages"] for target in targets.values()):
        stages["stage-occam"] = ("/ack/lib/ack/em_occam", "lang/occam/comp/+em_occam/em_occam")
    models = algol_models(targets)
    for model in models:
        name = "em_a68s" + model
        stages["stage-a68s" + model] = ("/ack/lib/ack/" + name, "util/int/+" + name + "/" + name)
    if any(name in targets for name in ("em22", "em24", "em44", "emvm")) or models:
        stages["stage-em-int"] = ("/ack/lib/ack/em_int", "util/int/+int/int")
    if "occam" in targets.get("emvm", {}).get("languages", []):
        stages["stage-emvm-host"] = ("/ack/lib/ack/emvm_host", "util/emvm/+emvm_host/emvm_host")
    by_native = {str(NATIVE / relative): name for name, (_, relative) in stages.items()}
    modules = {virtual: {"module": name + ".mjs", "wasm": name + ".wasm"}
               for name, (virtual, _) in stages.items() if name != "ack-driver"}
    common = set(modules)
    # Named Pascal replay decodes its compact EM only for debug builds.
    if not external_only and "pascal" in targets.get("em44", {}).get("languages", []):
        decoder = "/ack/lib/ack/em_decode"
        stages["stage-decode"] = (decoder, "util/misc/+em_decode/em_decode")
        modules[decoder] = {"module": "stage-decode.mjs", "wasm": "stage-decode.wasm"}
    # External EM ingress (doc/EXTERNAL-EM.md) encodes readable .e input with
    # em_encode. Only the targets qualified for that route load the stage.
    external = external_em_capability(targets).get("targets", ())
    if external:
        stages["stage-encode"] = (EM_ENCODE, "util/misc/+em_encode/em_encode")
        modules[EM_ENCODE] = {"module": "stage-encode.mjs", "wasm": "stage-encode.wasm"}
    details = {}
    old_names = {"/ack/lib/ack/cpm/ncg": "stage-ncg",
                 "/ack/lib/ack/cpm/top": "stage-top",
                 "/ack/lib/ack/cpm/as": "stage-as",
                 "/ack/lib/ack/em_led": "stage-led",
                 "/ack/bin/aslod": "stage-aslod"}
    for target, contract in targets.items():
        programs = descriptor_programs(Path("plat") / target / "descr", target)
        for virtual in sorted(programs):
            if virtual not in exports:
                raise RuntimeError("platform program has no native export: " + virtual)
            native = exports[virtual]
            name = by_native.get(native)
            if name is None:
                name = old_names.get(virtual, "stage-" + virtual.removeprefix("/ack/").replace("/", "-"))
                if name in stages:
                    raise RuntimeError("duplicate stage asset name: " + name)
                relative = Path(native).relative_to(NATIVE).as_posix()
                stages[name] = (virtual, relative)
                by_native[native] = name
            modules[virtual] = {"module": name + ".mjs", "wasm": name + ".wasm"}
        extra = {EM_ENCODE} if target in external else set()
        details[target] = contract | {"stages": sorted(common | programs | extra)}
    return stages, modules, details


def external_em_capability(targets):
    """External EM models and their qualified destinations in this package."""
    models = {}
    for model, (word, pointer, qualified) in EXTERNAL_EM_MODELS.items():
        supported = [target for target in qualified if target in targets]
        if supported:
            models[model] = {"word": word, "pointer": pointer, "targets": supported}
    if not models:
        return {}
    return {"models": models, "runtimes": ["c"],
            "targets": [target for model in models.values() for target in model["targets"]]}


def native_build(source, jobs, targets, external_only=False):
    NATIVE.mkdir(parents=True, exist_ok=True)
    # Keep the independently tested CP/M runner available even in a package
    # explicitly selecting another target. It is not advertised for that target.
    native_targets = sorted(set(targets) | {"cpm"})
    makefile, count = re.subn(r"^PLATS = all$", "PLATS = " + " ".join(native_targets),
                             Path("Makefile").read_text(), flags=re.MULTILINE)
    if count != 1:
        raise RuntimeError("ACK platform build definition changed; review the target inventory")
    if external_only:
        # Ask the native graph for the selected exports, allowing it to build
        # any host tools needed to *produce* the C libraries from source.
        exports = {"bin/ack", "lib/ack/em_opt", "lib/ack/em_encode", "lib/ack/em_int"}
        for name in targets:
            exports.update(program.removeprefix("/ack/") for program in
                           descriptor_programs(Path("plat") / name / "descr", name))
        exports.update(external_em_runtime_paths(targets))
        goals = [str(NATIVE / "staging" / path) for path in sorted(exports)]
        goals.append("plat/cpm/emu/+emu")
        makefile += ("\n.PHONY: external-em-package\nexternal-em-package: $(OBJ)/build.ninja\n"
                     "\t$(NINJA) -f $(OBJ)/build.ninja " + " ".join(goals) + "\n")
    (NATIVE / "Makefile").write_text(makefile)
    # Export only this build's outputs, including when a previous invocation
    # selected different targets. Native object caching remains available.
    if (NATIVE / "staging").exists():
        shutil.rmtree(NATIVE / "staging")
    temporary = source / NATIVE.parent / "tmp"
    temporary.mkdir(parents=True, exist_ok=True)
    env = os.environ | {"TMP": str(temporary), "TMPDIR": str(temporary)}
    lua = shutil.which("lua") or shutil.which("lua5.4") or shutil.which("lua5.3")
    missing = [name for name in ("make", "ninja", "cc", "flex", "bison", "m4", "pkg-config")
               if not shutil.which(name)]
    if not lua:
        missing.append("lua")
    if missing:
        raise RuntimeError("missing native dependencies: " + ", ".join(missing))
    command = ["make", "-f", str(NATIVE / "Makefile"), "OBJ=" + str(NATIVE),
               "DEFAULT_PLATFORM=cpm", "PREFIX=" + str(source / NATIVE / "staging"),
               "LUA=" + lua, "PYTHON=" + sys.executable,
               "NINJA=ninja -j" + str(jobs), "AB_SANDBOX=no"]
    if external_only:
        command.append("external-em-package")
        run(command, env=env)
        return command
    command.extend(["+compiler", "plat/cpm/emu/+emu"])
    # Only the compact EM22/EMVM platform tests load this runner into the
    # selected native build graph. Other EM models and Algol use util/int;
    # asking make for this unrelated goal breaks fresh single-target builds.
    if any(name in targets for name in ("em22", "emvm")):
        command.append("util/emvm/+emvm")
    if "z80bench" in targets:
        command.append("plat/z80bench/emu/+emu")
    if "pc86" in targets:
        command.append("plat/pc86/emu/+emu")
    if "minix68k" in targets:
        command.append("plat/minix68k/emu/+emu")
    algol_targets = [name for name, details in targets.items() if "algol68" in details["languages"]]
    if algol_targets:
        command.extend(["lang/a68s/+all", *["lang/a68s/+all_" + name for name in algol_targets]])
    if algol_targets or any(name in targets for name in ("em22", "em24", "em44", "emvm")):
        command.append("+em-interpreter")
    if "occam" in targets.get("emvm", {}).get("languages", []):
        command.append("util/emvm/+emvm_host")
    run(command, env=env)
    return command


def read_recipes():
    """Read only the simple C/archive recipes emitted by ACK's build system.

    Commands are tokenized and passed as argv, never evaluated as shell text.
    Unexpected graph or command shapes fail closed instead of inventing inputs.
    """
    recipes = {}
    output = None
    for line in (NATIVE / "build.ninja").read_text().splitlines():
        match = re.fullmatch(r"build (\S+) :rule(?: .*)?", line)
        if line.startswith("build "):
            output = match.group(1) if match else None
        elif output and line.startswith(" command= sh "):
            script = Path(line.removeprefix(" command= sh "))
            for command in script.read_text().splitlines():
                if not (command.startswith("( ") and command.endswith(" )")):
                    continue
                argv = shlex.split(command[2:-2])
                if "-o" in argv and argv[argv.index("-o") + 1] == output:
                    # Replacing the compiler with emcc must also remove a native cache launcher.
                    if Path(argv[0]).name in {"ccache", "sccache"} and not argv[1].startswith("-"):
                        argv = argv[1:]
                    recipes[output] = ("cc", argv)
                elif len(argv) > 3 and argv[1] == "cqs" and argv[2] == output:
                    recipes[output] = ("ar", argv)
    return recipes


def dependency_closure(recipes, stages):
    selected = {}

    def visit(output):
        if output in selected:
            return
        if output not in recipes:
            raise RuntimeError("missing native compiler recipe: " + output)
        kind, argv = recipes[output]
        selected[output] = (kind, argv)
        for item in argv[1:]:
            if item != output and item.endswith((".o", ".a")):
                if not item.startswith(str(NATIVE) + "/"):
                    raise RuntimeError("unexpected native link input: " + item)
                visit(item)

    for _, relative in stages.values():
        visit(str(NATIVE / relative))
    return selected


def wasm_path(native):
    return str(OBJECTS / Path(native).relative_to(NATIVE))


def rebuild_stages(recipes, stages, emcc, output, jobs):
    include = NATIVE.parent / "include"
    include.mkdir(parents=True, exist_ok=True)
    (include / "em_path.h").write_text('#define EM_DIR "/ack"\n#define ACK_PATH "share/ack/descr"\n')
    commands = []
    for native, (kind, original) in recipes.items():
        if kind != "cc" or "-c" not in original:
            continue
        destination = Path(wasm_path(native))
        destination.parent.mkdir(parents=True, exist_ok=True)
        argv = [emcc, "-I" + str(include)] + original[1:]
        argv[argv.index("-o") + 1] = str(destination)
        argv += ["-O2", "-g0"]
        commands.append(argv)
    print("Compiling", len(commands), "WebAssembly objects", flush=True)
    # Keep failure logs attached to the failing command while independent C
    # compilations use the requested bounded job count.
    def compile_one(command):
        try:
            run(command, capture=True)
        except subprocess.CalledProcessError as error:
            print(shlex.join(command), file=sys.stderr)
            print(error.stdout, file=sys.stderr)
            raise
    with ThreadPoolExecutor(max_workers=jobs) as pool:
        list(pool.map(compile_one, commands))
    emar = str(Path(emcc).with_name("emar"))
    if not Path(emar).is_file():
        raise RuntimeError("emar must accompany emcc: " + emar)
    for native, (kind, original) in recipes.items():
        if kind != "ar":
            continue
        destination = Path(wasm_path(native))
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.unlink(missing_ok=True)
        command = [emar, "rcsD", str(destination)] + [wasm_path(p) for p in original[3:]]
        run(command)
        commands.append(command)
    for name, (_, relative) in stages.items():
        native = str(NATIVE / relative)
        kind, original = recipes[native]
        if kind != "cc" or "-c" in original:
            raise RuntimeError("stage is not a native link recipe: " + native)
        command = [emcc] + [wasm_path(p) if p.endswith((".o", ".a")) else p
                           for p in original[1:]]
        command[command.index("-o") + 1] = str(output / (name + ".mjs"))
        command += LINK_FLAGS
        print("Linking", name, flush=True)
        run(command)
        commands.append(command)
    return commands


def canonical_archive(data):
    """Normalize only ACK archive metadata; member contents/index stay intact."""
    result = bytearray(data)
    if int.from_bytes(result[:2], "little") != 0o177454:
        raise RuntimeError("unexpected target archive format")
    offset = 2
    while offset < len(result):
        if offset + 26 > len(result):
            raise RuntimeError("truncated target archive header")
        size = (int.from_bytes(result[offset + 22:offset + 24], "little") << 16
                | int.from_bytes(result[offset + 24:offset + 26], "little"))
        if offset + 26 + size > len(result):
            raise RuntimeError("truncated target archive member")
        # ar_date (two little-endian words), uid, gid, mode. ACK's linker uses
        # none of these fields; preserving member offsets keeps its index valid.
        result[offset + 14:offset + 22] = b"\0" * 6 + (0o644).to_bytes(2, "little")
        offset += 26 + size
        # Current aal writes zero padding after every odd-sized member. Accept
        # retained archives without a final pad too; preserve all payload and
        # padding bytes instead of hiding nondeterminism during packaging.
        if offset < len(result):
            offset += size & 1
    if offset != len(result):
        raise RuntimeError("invalid target archive padding")
    return bytes(result)


def build_cpm_runner(emcc, output):
    """Reuse the native runner's CPU/BDOS/files, replacing its debugger host.

    The generated BDOS header comes from the same native build and assembler
    used by the independently executed reference runner. No external ROM or
    operating-system image is included.
    """
    emulator = Path("plat/cpm/emu")
    sources = [str(emulator / name) for name in
               ("main.c", "biosbdos.c", "fileio.c", "intel_8080_emulator.c")]
    sources.append("wasm/cpm-host.c")
    command = [emcc, "-I" + str(emulator),
               "-I" + str(NATIVE / "plat/cpm/emu/+bdos_c"),
               *sources, "-o", str(output / "cpmemu.mjs"), *RUNNER_LINK_FLAGS]
    print("Linking bounded CP/M execution worker", flush=True)
    run(command)
    return command


def general_runtime_paths(staging, targets, all_targets):
    paths = []
    for path in (staging / "share/ack").rglob("*"):
        if not path.is_file():
            continue
        relative = path.relative_to(staging / "share/ack")
        # Include the selected runtimes and shared headers (Linux, MINIX,
        # DOS, Darwin and EM each export a shared include directory). Do not
        # let cached, unselected platform payloads change subset packages.
        if relative.parts[0] in all_targets and relative.parts[0] not in targets:
            continue
        if relative.parts[0] == "descr" and relative.name not in {"fe", *targets}:
            continue
        paths.append(path.relative_to(staging).as_posix())
    if targets.get("minix68k", {}).get("algolRuntimeProfile") and (
        "share/ack/minix68k/libem-softfloat.a" not in paths
    ):
        raise RuntimeError("staging lacks the declared MINIX68K software floating-point archive")
    for model in algol_models(targets):
        # These are portable EM compiler data, not host executables. The real
        # image wrapper resolves them beside its installed virtual entry point.
        paths.extend(["lib/ack/em_a68s" + model + ".out", "lib/ack/em_a68s_init" + model])
    return paths


def package_filesystem(output, targets, all_targets, external_only=False):
    staging = NATIVE / "staging"
    paths = (external_em_runtime_paths(targets) if external_only else
             general_runtime_paths(staging, targets, all_targets))
    files = []
    inventory = []
    for relative in sorted(set(paths)):
        data = (staging / relative).read_bytes()
        native_digest = hashlib.sha256(data).hexdigest()
        if relative.endswith(".a"):
            data = canonical_archive(data)
        files.append({"path": "/ack/" + relative,
                      "data": base64.b64encode(data).decode("ascii")})
        inventory.append({"path": "/ack/" + relative, "bytes": len(data),
                          "nativeSha256": native_digest,
                          "sha256": hashlib.sha256(data).hexdigest()})
    write_json(output / "filesystem.json", {"schemaVersion": 1, "files": files})
    return inventory


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--jobs", type=int, default=min(4, os.cpu_count() or 1))
    parser.add_argument("--emcc", default="emcc")
    parser.add_argument("--profile", choices=("general", "external-em"), default="general",
                        help="build the full compiler or just the external-EM backend and C runtime")
    parser.add_argument("--targets", nargs="+",
                        help="all (default), or one or more maintained platform identifiers")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args(argv)
    source = Path(__file__).resolve().parents[1]
    os.chdir(source)
    external_only = args.profile == "external-em"
    build_root = Path(".obj/wasm/profiles/external-em" if external_only else ".obj/wasm")
    global NATIVE, OBJECTS
    NATIVE, OBJECTS = build_root / "native", build_root / "objects"
    try:
        targets, all_targets = select_targets(source, args.targets, external_only)
        read_web_assets(source, external_only)  # Reject a broken adapter before touching build outputs.
    except ValueError as error:
        parser.error(str(error))
    if args.jobs < 1 or args.jobs > 64:
        parser.error("--jobs must be between 1 and 64")
    if not re.fullmatch(r"[A-Za-z0-9_./-]+", str(source)):
        parser.error("ACK's upstream build requires a source path without spaces/metacharacters")
    emcc = shutil.which(args.emcc)
    if not emcc:
        parser.error("install Emscripten " + EMSCRIPTEN_VERSION + " and activate its environment")
    emcc = str(Path(emcc).resolve())
    try:
        version = emscripten_version(run([emcc, "--version"], capture=True).stdout)
    except ValueError as error:
        parser.error(str(error))
    output = (args.output or build_root / "package").resolve()
    if output.is_relative_to(source) and not output.is_relative_to(source / ".obj"):
        parser.error("an output inside the source checkout must be below .obj")
    output.mkdir(parents=True, exist_ok=True)
    # Target selection can shrink between builds. Do not retain obsolete stage
    # files in the manifest or silently remove unrelated output-directory files.
    try:
        clear_generated_package(output)
    except ValueError as error:
        parser.error(str(error))
    # A failed build must never leave a previous success manifest in place.
    (output / "manifest.json").unlink(missing_ok=True)
    before = source_metadata(source, excluded_paths=BUILD_PRODUCTS + ("bdos.img",))
    web_assets = read_web_assets(source, external_only)  # Bind copied bytes to the recorded source snapshot.
    native_command = native_build(source, args.jobs, targets, external_only)
    native_versions = native_tool_versions(native_command)
    stages, stage_modules, target_details = compiler_stages(targets, external_only)
    commands = rebuild_stages(dependency_closure(read_recipes(), stages), stages, emcc, output, args.jobs)
    commands.append(build_cpm_runner(emcc, output))
    filesystem_inventory = package_filesystem(output, targets, all_targets, external_only)
    # Keep the editor and its explicit offline installer beside the compiler.
    # A host can serve this flat directory at any nested URL without rewriting
    # imports or broadening the service worker's scope beyond this package.
    for name, data in web_assets.items():
        (output / name).write_bytes(data)
    shutil.copyfile(source / "Copyright", output / "ACK-Copyright.txt")
    # f2c and its F77/I77 runtime carry their own permissive AT&T/Bellcore
    # notice. Retain the exact notice alongside every exported runtime archive.
    if not external_only:
        fortran_notice = source / "lang/fortran/comp/Notice"
        for runtime in ("libF77", "libI77"):
            if (source / "lang/fortran/lib" / runtime / "Notice").read_bytes() != fortran_notice.read_bytes():
                raise RuntimeError("Fortran component notices differ; review package attribution")
        shutil.copyfile(fortran_notice, output / "Fortran-NOTICE.txt")
    # The target C library includes termcap. Preserve the distribution notice
    # from the same source revision as the archive, including its attribution.
    termcap = (source / "lang/cem/libcc.ansi/core/misc/termcap.c").read_text()
    termcap_notice = re.match(r"/\*.*?\*/", termcap, flags=re.DOTALL)
    if not termcap_notice or "Copyright Joypace Ltd" not in termcap_notice.group():
        raise RuntimeError("termcap attribution changed; review target libc licensing")
    (output / "Joypace-NOTICE.txt").write_text(termcap_notice.group() + "\n")
    # Preserve the CPU core's separate public-domain attribution verbatim.
    cpu_source = (source / "plat/cpm/emu/intel_8080_emulator.c").read_text()
    notice = re.match(r"/\*.*?\*/", cpu_source, flags=re.DOTALL)
    if not notice or "public domain" not in notice.group():
        raise RuntimeError("8080 CPU attribution changed; review runner licensing")
    (output / "8080-NOTICE.txt").write_text(notice.group() + "\n")
    shutil.copyfile(Path(emcc).parent / "LICENSE", output / "Emscripten-LICENSE.txt")
    shutil.copyfile(Path(emcc).parent / "system/lib/libc/musl/COPYRIGHT",
                    output / "musl-COPYRIGHT.txt")
    for component in ("compiler-rt", "libunwind", "libcxxabi"):
        shutil.copyfile(Path(emcc).parent / ("system/lib/" + component + "/LICENSE.TXT"),
                        output / (component + "-LICENSE.txt"))
    after = source_metadata(source, excluded_paths=BUILD_PRODUCTS + ("bdos.img",))
    if (before["revision"], before["sha256"]) != (after["revision"], after["sha256"]):
        raise RuntimeError("source changed during build; rerun before recording a qualified package")
    # Extraction precedes the source snapshot. Re-derive it now as well as
    # checking the exported bytes so a pre-snapshot edit cannot leave stale
    # metadata in an otherwise source-matched package.
    verify_packaged_data_models(source, targets, filesystem_inventory)
    provenance = {"repository": after["repository"], "revision": after["revision"],
                  "sourceTreeSha256": after["sha256"], "dirty": after["dirty"],
                  "changedPaths": after["changedPaths"], "sourceFileCount": len(after["files"])}
    native_inventory = staged_inventory(NATIVE / "staging")
    native_identity = {
        "ackSha256": sha256(NATIVE / "staging/bin/ack"),
        "emuSha256": sha256(NATIVE / "plat/cpm/emu/+emu/emu"),
        "toolchainSha256": native_inventory["sha256"],
        "toolchainFileCount": native_inventory["fileCount"],
    }
    external_em = external_em_capability(targets)
    manifest = {
        "schemaVersion": 1,
        "driver": {"module": "ack-driver.mjs", "wasm": "ack-driver.wasm"},
        "runner": {"module": "cpmemu.mjs", "wasm": "cpmemu.wasm",
                   "cpu": "8080", "target": "cpm", "apiVersion": 1,
                   "initialMemoryBytes": 16777216, "maximumMemoryBytes": 67108864,
                   "stackBytes": 1048576, "maximumProgramBytes": 65020},
        "stages": stage_modules,
        "filesystem": "filesystem.json", "filesystemFileCount": len(filesystem_inventory),
        "filesystemInventory": filesystem_inventory,
        "native": native_identity,
        **({"nativeMinix68kRunnerSha256": sha256(NATIVE / "plat/minix68k/emu/+emu/emu")}
           if "minix68k" in targets else {}),
        "sourceExcludedPaths": list(BUILD_PRODUCTS + ("bdos.img",)),
        "source": provenance,
        "toolchain": {"emscriptenVersion": EMSCRIPTEN_VERSION,
                      "expectedReleaseArchiveId": EMSCRIPTEN_RELEASE,
                      "compilerSourceRevision": EMSCRIPTEN_COMPILER_COMMIT,
                      "emcc": version},
        "limits": {"initialMemoryBytes": 16777216, "maximumMemoryBytes": 134217728,
                   "stackBytes": 4194304},
        "capabilities": {**({"profile": "external-em"} if external_only else {}),
                         "languages": [language for language in ("em", "c", "pascal", "modula2", "basic", "fortran", "occam", "algol68")
                                        if any(language in target["languages"] for target in targets.values())],
                         "targets": list(targets), "optimization": [0, 1],
                         "defaultTarget": "cpm" if "cpm" in targets else next(iter(targets)),
                         "dataModelSchemaVersion": 1,
                         "targetDetails": target_details,
                         **({"externalEm": external_em} if external_em else {})},
        "files": package_file_inventory(output),
    }
    write_json(output / "manifest.json", manifest)
    archive = package_archive(output, external_only)
    write_json(build_root / "build-receipt.json", {
        "schemaVersion": 1, "source": provenance, "nativeCommand": native_command,
        "nativeBuildTools": native_versions,
        "wasmCommands": commands, "linkFlags": LINK_FLAGS,
        "runnerLinkFlags": RUNNER_LINK_FLAGS,
        "manifestSha256": sha256(output / "manifest.json"),
        "archive": {"path": str(archive), "sha256": sha256(archive),
                    "bytes": archive.stat().st_size},
        "archiveNormalization": "member timestamp/uid/gid=0; mode=0644; contents and offsets preserved",
    })
    print("Built Wasm package:", output)
    print("Distributable archive:", archive)


if __name__ == "__main__":
    main()
