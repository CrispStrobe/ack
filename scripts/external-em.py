#!/usr/bin/env python3
"""Build externally generated EM with an explicit model, runtime and target.

ACK accepts readable EM (.e) and compact EM (.k/.m) from any producer, but its
platform descriptors choose a startup routine and language library only from
a *source* suffix such as .c. Without a runtime selection, an external module
still links: main's return value is then silently discarded (exit status 0).
This driver makes the external-EM contract explicit:

* the module's ``mes 2,W,P`` header must match the selected model;
* a runtime must be named (currently ``c``: ACK's ANSI C startup and libc);
* the build target must be a qualified destination for that model.

See doc/EXTERNAL-EM.md for the full contract.
"""

import argparse
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

# model -> (word size, pointer size, destinations ACK can build from that EM)
MODELS = {
    "em22": (2, 2, ("em22", "cpm", "pc86", "msdos86")),
    "em44": (4, 4, ("em44", "linux386")),
}
# Destinations whose process exit status carries main's result. CP/M has no
# exit status: ACK's startup returns to the command processor. A bare pc86
# boot image prints "Halted." and stops; there is no process to report one.
EXIT_STATUS = {"em22": True, "em44": True, "linux386": True, "cpm": False, "pc86": False,
               "msdos86": True}
# Console line ending written for "\n": ACK's CP/M library emits CR LF and
# pc86's BIOS console LF CR.
NEWLINE = {"em22": b"\n", "em44": b"\n", "linux386": b"\n", "cpm": b"\r\n", "pc86": b"\n\r",
           "msdos86": b"\r\n"}
# runtime -> ACK driver flag selecting that language's startup/libraries
RUNTIMES = {"c": "-.c"}
HEADER = re.compile(rb"^[ \t]*mes[ \t]+2[ \t]*,[ \t]*(\d+)[ \t]*,[ \t]*(\d+)[ \t]*$")
EXTENSIONS = (".e", ".k", ".m")
EOUT_MAGIC = 0x0EAD


class ExternalEMError(ValueError):
    """An external EM input or request violates the contract."""


def read_header(data):
    """Return (word, pointer) from the first non-comment line of readable EM."""
    for line in data.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith(b"#"):
            continue
        match = HEADER.match(line)
        if not match:
            raise ExternalEMError("readable EM must start with 'mes 2,<word>,<pointer>'")
        return int(match.group(1)), int(match.group(2))
    raise ExternalEMError("readable EM is empty")


def validate_request(model, runtime, target, source, data=None):
    """Check a build request; returns the ACK flags it implies."""
    if model not in MODELS:
        raise ExternalEMError("unknown EM model %r (qualified: %s)" % (model, ", ".join(MODELS)))
    if runtime not in RUNTIMES:
        raise ExternalEMError("an explicit runtime is required (qualified: %s)" % ", ".join(RUNTIMES))
    word, pointer, targets = MODELS[model]
    if target not in targets:
        raise ExternalEMError("target %r is not qualified for %s (qualified: %s)"
                              % (target, model, ", ".join(targets)))
    suffix = Path(source).suffix
    if suffix not in EXTENSIONS:
        raise ExternalEMError("external EM input must be .e, .k or .m, not %r" % suffix)
    if suffix == ".e" and data is not None:
        found = read_header(data)
        if found != (word, pointer):
            raise ExternalEMError("module declares word/pointer %d/%d but %s requires %d/%d"
                                  % (found + (model, word, pointer)))
    return ["-m" + target, RUNTIMES[runtime]]


def check_eout(data, model):
    """Validate an EM load image header (e.out) for the selected model."""
    word, pointer, _ = MODELS[model]
    if len(data) < 12 or int.from_bytes(data[0:2], "little") != EOUT_MAGIC:
        raise ExternalEMError("not an EM load image")
    found = (int.from_bytes(data[8:10], "little"), int.from_bytes(data[10:12], "little"))
    if found != (word, pointer):
        raise ExternalEMError("load image is %d/%d, expected %d/%d" % (found + (word, pointer)))
    return {"word": word, "pointer": pointer, "bytes": len(data)}


def check_pc86(data):
    """Validate a pc86 boot floppy image: a boot sector, then the program."""
    if len(data) <= 512 or len(data) > 512 + 0x10000 or data[510:512] != b"\x55\xaa":
        raise ExternalEMError("not a pc86 boot image")
    return {"bytes": len(data)}


def check_dos_com(data):
    """Validate a DOS .COM program: raw code loaded at 0x100 in one segment."""
    if not data or len(data) > 0xFF00 or data[:2] in (b"MZ", b"ZM") or data[:4] == b"\x7fELF":
        raise ExternalEMError("not a DOS .COM program")
    return {"bytes": len(data)}


def driver_path(ack, env):
    """Resolve the executable from the invoking directory before changing cwd."""
    name = os.fspath(ack)
    if not os.path.dirname(name):
        found = shutil.which(name, path=os.pathsep.join(os.get_exec_path(env)))
        if not found:
            raise ExternalEMError("ACK driver not found on PATH: %s" % name)
        name = found
    return Path(name).absolute()


def build(ack, model, runtime, target, source, output, optimize=False, env=None, timeout=120):
    """Link one EM source or an ordered sequence of EM and optional C sources.

    Return the equivalent ACK command with the published output path.
    """
    sources = [source] if isinstance(source, (str, os.PathLike)) else list(source)
    sources = [Path(path).absolute() for path in sources]
    output = Path(output).resolve()
    flags = None
    stems = set()
    for path in sources:
        if path.name.startswith("-") or path.stem in stems:
            raise ExternalEMError("entrypoints need distinct basenames that do not begin with a hyphen")
        stems.add(path.stem)
        if path.suffix in EXTENSIONS:
            data = path.read_bytes() if path.suffix == ".e" else None
            flags = validate_request(model, runtime, target, path, data)
        elif path.suffix != ".c":
            raise ExternalEMError("external EM entrypoints must be .e, .k, .m or .c")
        if path.resolve() == output or (output.exists() and path.samefile(output)):
            raise ExternalEMError("output must be distinct from every input")
    if flags is None:
        raise ExternalEMError("at least one EM entrypoint (.e, .k or .m) is required")

    env = dict(os.environ if env is None else env)
    # Keep caller-relative SDK and temporary directories meaningful after
    # chdir. Empty/unset values retain the driver's normal fallback order.
    for variable in ("ACKDIR", "TMPDIR", "TMP", "temp", "TEMP"):
        if env.get(variable):
            env[variable] = os.path.abspath(env[variable])
    command = [str(driver_path(ack, env)), *flags] + (["-O"] if optimize else [])
    command += [str(path) for path in sources]
    # ACK derives intermediates from basenames. Keep them private even when
    # two builds share inputs or publish into the same directory.
    with tempfile.TemporaryDirectory(prefix=".ack-em-", dir=output.parent) as work:
        # Intermediate names must also be distinct under the output volume's
        # case and Unicode rules, which may differ from the source volume's.
        if len(stems) > 1:
            with tempfile.TemporaryDirectory(dir=work) as probe:
                for stem in stems:
                    try:
                        (Path(probe) / (stem + ".o")).touch(exist_ok=False)
                    except FileExistsError:
                        raise ExternalEMError("entrypoint basenames collide on the output filesystem") from None
        linked = Path(work) / "linked"
        result = subprocess.run([*command, "-o", str(linked)], cwd=work, env=env,
                                capture_output=True, timeout=timeout)
        if result.returncode != 0:
            raise ExternalEMError("ack failed (%d): %s" % (result.returncode,
                                                           result.stderr.decode(errors="replace").strip()))
        if target == model:
            check_eout(linked.read_bytes(), model)
        elif target == "pc86":
            check_pc86(linked.read_bytes())
        elif target == "msdos86":
            check_dos_com(linked.read_bytes())
        linked.replace(output)
    return [*command, "-o", str(output)]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--ack", required=True, help="ACK driver (bin/ack)")
    parser.add_argument("--model", required=True, choices=sorted(MODELS))
    parser.add_argument("--runtime", required=True, choices=sorted(RUNTIMES))
    parser.add_argument("--target", help="destination platform (default: the EM model itself)")
    parser.add_argument("-O", dest="optimize", action="store_true")
    parser.add_argument("-o", dest="output", type=Path, required=True)
    parser.add_argument("source", type=Path, nargs="+", help="ordered EM modules and optional ANSI C sources")
    args = parser.parse_args(argv)
    env = dict(os.environ)
    try:
        ack = driver_path(args.ack, env)
        env.setdefault("ACKDIR", str(ack.resolve().parents[1]))
        build(ack, args.model, args.runtime, args.target or args.model, args.source,
              args.output, args.optimize, env)
    except (ExternalEMError, OSError, subprocess.TimeoutExpired) as error:
        print("external-em: " + str(error), file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
