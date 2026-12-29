#!/usr/bin/env python3
"""Package a native full EM runner from an identified SDK or Windows build."""

import argparse
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import platform
import re
import signal
import stat
import struct
import subprocess
import tarfile
import tempfile


HOST = platform.system().lower() + "-" + platform.machine().lower()
if HOST == "windows-amd64":
    HOST = "windows-x86_64"
WINDOWS = HOST == "windows-x86_64"
ROOT = Path(__file__).resolve().parents[1]
SUPPORTED_HOSTS = ("linux-x86_64", "darwin-arm64")
REPOSITORY = "https://github.com/CrispStrobe/ack"
PRODUCT = "ack-em-runner"
ENTRY = "bin/em_int.exe" if WINDOWS else "bin/em_int"
COPYRIGHT = "share/doc/ack/Copyright"
SOURCE_TEXT = "share/doc/ack/SOURCE.txt"
MEMBERS = {
    "ack/lib/ack/em_int": ENTRY,
    "ack/SOURCE.json": "SOURCE.json",
    "ack/" + COPYRIGHT: COPYRIGHT,
    "ack/" + SOURCE_TEXT: SOURCE_TEXT,
}


def json_bytes(value):
    return (json.dumps(value, indent=2) + "\n").encode()


def digest(data):
    return hashlib.sha256(data).hexdigest()


def artifact(name, data):
    return {"filename": name, "bytes": len(data), "sha256": digest(data)}


def read_sdk(sdk):
    if not sdk.name.endswith(".tar.gz"):
        raise ValueError("expected an SDK .tar.gz")
    manifest_path = sdk.with_name(sdk.name[:-7] + ".manifest.json")
    manifest = json.loads(manifest_path.read_bytes())
    archive_bytes = sdk.read_bytes()
    sdk_artifact = manifest.pop("artifact")
    if sdk_artifact != artifact(sdk.name, archive_bytes):
        raise ValueError("SDK filename, length or SHA-256 disagrees with its adjacent manifest")
    if HOST not in SUPPORTED_HOSTS or manifest["host"] != HOST:
        raise ValueError(f"expected a matching native SDK for {HOST} (supported: {', '.join(SUPPORTED_HOSTS)})")
    if (manifest["schemaVersion"] != 1 or manifest["repository"] != REPOSITORY
            or not re.fullmatch(r"[0-9a-f]{40}", manifest["revision"])
            or not re.fullmatch(r"[0-9a-f]{40}", manifest["sourceTree"])
            or manifest["sourceUrl"] != REPOSITORY + "/tree/" + manifest["revision"]
            or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", manifest["version"])):
        raise ValueError("unsupported SDK source or version")

    payload = {}
    # Read only named regular members. No SDK-controlled paths are extracted.
    with tarfile.open(fileobj=io.BytesIO(archive_bytes), mode="r|gz") as archive:
        for member in archive:
            name = MEMBERS.get(member.name)
            if name is None:
                continue
            if name in payload or not member.isfile():
                raise ValueError("duplicate or non-regular SDK member: " + member.name)
            if name == ENTRY and not member.mode & 0o111:
                raise ValueError("SDK interpreter lacks execute permission")
            payload[name] = archive.extractfile(member).read()
    if set(payload) != set(MEMBERS.values()):
        raise ValueError("SDK is missing the full interpreter, source identity or notices")
    if json.loads(payload["SOURCE.json"]) != manifest:
        raise ValueError("SDK internal and adjacent source identities disagree")
    pointer = payload[SOURCE_TEXT].decode().splitlines()
    if (not payload[COPYRIGHT].strip()
            or "Source and full historical notices: " + manifest["sourceUrl"] not in pointer
            or "Git revision: " + manifest["revision"] not in pointer
            or "Git tree: " + manifest["sourceTree"] not in pointer):
        raise ValueError("invalid SDK copyright notice or source pointer")
    return manifest, sdk_artifact, payload


def windows_source():
    def git(*args):
        return subprocess.check_output(["git", "-C", str(ROOT), *args], text=True).strip()

    if not WINDOWS:
        raise ValueError("the Windows runner requires a Windows x64 build host")
    if git("status", "--porcelain", "--untracked-files=all"):
        raise ValueError("package the Windows interpreter from a clean checkout")
    revision = git("rev-parse", "HEAD")
    return {
        "schemaVersion": 1, "repository": REPOSITORY, "host": HOST,
        "revision": revision, "version": revision,
        "sourceTree": git("rev-parse", "HEAD^{tree}"),
        "sourceUrl": REPOSITORY + "/tree/" + revision,
        "buildTarget": "+em-interpreter", "runtime": "UCRT64",
    }


def windows_payload():
    source = windows_source()
    exe = ROOT / ".obj/staging/lib/ack/em_int.exe"
    if not stat.S_ISREG(exe.lstat().st_mode):
        raise ValueError("expected a regular staged Windows interpreter")
    pointer = ("Amsterdam Compiler Kit - CrispStrobe fork\n"
               "Source and full historical notices: " + source["sourceUrl"] + "\n"
               "Git revision: " + source["revision"] + "\n"
               "Git tree: " + source["sourceTree"] + "\n")
    return source, None, {ENTRY: exe.read_bytes(), "SOURCE.json": json_bytes(source),
                          COPYRIGHT: (ROOT / "Copyright").read_bytes(), SOURCE_TEXT: pointer.encode()}


def windows_imports(program, objdump):
    # Inspect the exact bytes that will be probed and shipped. Reject DLLs
    # outside the Windows system runtime instead of depending on MSYS2 PATH.
    report = subprocess.check_output([objdump, "-p", str(program)], timeout=15)
    imports = sorted({dll.decode("ascii").lower()
                      for dll in re.findall(rb"DLL Name:\s+(\S+)", report)})
    if "kernel32.dll" not in imports or not any(
            dll == "ucrtbase.dll" or dll.startswith("api-ms-win-crt-") for dll in imports):
        raise ValueError("expected Windows x64 UCRT imports")
    for dll in imports:
        if dll not in ("kernel32.dll", "ucrtbase.dll") and not re.fullmatch(
                r"api-ms-win-crt-[a-z0-9-]+[.]dll", dll):
            raise ValueError("unexpected Windows dependency: " + dll)
    return imports


def exit_image(width):
    # Linked output for 'pro $_m_a_i_n,0; loc 7; loc 1; mon; end 0',
    # with 'mes 2,width,width' and exported entry. Exactly three instructions.
    header = struct.pack("<8H", 0x0EAD, 1, 0, 3, width, width, 0, 0)
    sizes = (4, 2, 1, 0, 0, 8, 0, 0)
    header += b"".join(size.to_bytes(width, "little") for size in sizes)
    text = bytes.fromhex("07 01 fe 59")
    # The assembler reserves the first eight data bytes for LIN and FIL.
    # One initialised zero word, followed by a repeat descriptor to fill
    # the remaining words. The procedure has zero locals and entry PC zero.
    data = bytes((3, 1)) + bytes(width) + b"\x00" + (8 // width - 1).to_bytes(width, "little")
    return header + text + data + bytes(2 * width)


def check_runner(executable, work, objdump="objdump"):
    if WINDOWS:
        if len(executable) < 64 or executable[:2] != b"MZ":
            raise ValueError("missing PE header")
        pe = struct.unpack_from("<I", executable, 60)[0]
        if (pe + 26 > len(executable) or executable[pe:pe+6] != b"PE\0\0\x64\x86"
                or struct.unpack_from("<H", executable, pe + 24)[0] != 0x20b):
            raise ValueError("expected an x64 PE32+ interpreter")
    elif HOST == "darwin-arm64":
        # Thin little-endian mach_header_64: MH_MAGIC_64, CPU_TYPE_ARM64, MH_EXECUTE.
        if (len(executable) < 32 or struct.unpack_from("<II4xI", executable)
                != (0xfeedfacf, 0x0100000c, 2)):
            raise ValueError("SDK interpreter is not a thin arm64 Mach-O executable")
    elif (len(executable) < 64 or executable[:7] != b"\x7fELF\x02\x01\x01"
          or struct.unpack_from("<H", executable, 18)[0] != 62):
        raise ValueError("SDK interpreter is not a little-endian x86_64 ELF executable")
    program = work / Path(ENTRY).name
    program.write_bytes(executable)
    program.chmod(0o755)
    imports = windows_imports(program, objdump) if WINDOWS else None
    env = {"SystemRoot": os.environ["SystemRoot"]} if WINDOWS else {}
    flags = ["--stop-status"] if WINDOWS else []
    for width in (2, 4):
        image = work / ("em%d%d.out" % (width, width))
        image.write_bytes(exit_image(width))
        # A source label alone cannot distinguish older builds lacking the
        # budget option or its exact next-PC diagnostic. Probe the actual executable.
        for options in ([], ["-n1"]):
            result = subprocess.run([program, *flags, *options, image.name], cwd=work, env=env,
                                    stdin=subprocess.DEVNULL, capture_output=True, timeout=10)
            if options:
                expected = b"instruction limit of 1 exceeded (1 executed, next EM PC 1)\n"
                passed = (result.returncode == (0x2098 if WINDOWS else -signal.SIGXCPU)
                          and result.stderr.endswith(expected))
            else:
                passed = result.returncode == (0x1007 if WINDOWS else 7) and not result.stderr
            if not passed or result.stdout:
                raise ValueError("SDK interpreter failed %s %s: status %s, stderr %r"
                                 % (image.name, options, result.returncode, result.stderr[-240:]))
    return imports


def archive_bytes(payload):
    raw = io.BytesIO()
    with gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0) as compressed:
        with tarfile.open(fileobj=compressed, mode="w", format=tarfile.USTAR_FORMAT) as archive:
            for name, data in sorted(payload.items()):
                member = tarfile.TarInfo(PRODUCT + "/" + name)
                member.size = len(data)
                member.mode = 0o755 if name == ENTRY else 0o644
                archive.addfile(member, io.BytesIO(data))
    return raw.getvalue()


def existing_matches(path, data):
    try:
        mode = path.lstat().st_mode
    except FileNotFoundError:
        return False
    if not stat.S_ISREG(mode) or path.read_bytes() != data:
        raise ValueError("conflicting existing runner package file: " + str(path))
    return True


def package(sdk, output, objdump="objdump"):
    source, input_artifact, payload = read_sdk(sdk) if sdk else windows_payload()
    output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output) as temporary:
        work = Path(temporary).resolve()
        imports = check_runner(payload[ENTRY], work, objdump)
        manifest = {
            "schemaVersion": 1,
            "product": PRODUCT,
            "version": source["version"],
            "host": HOST,
            "repository": REPOSITORY,
            "revision": source["revision"],
            "sourceTree": source["sourceTree"],
            "sourceUrl": source["sourceUrl"],
            "sourceSdkArtifact": input_artifact,
            "runner": {
                "runtimeVersion": 1, "apiVersion": 1, "imageVersion": 3, "profileVersion": 1,
                "models": ["em22", "em44"], "entrypoint": ENTRY, "core": "em_int",
                "instructionBudgetOption": "-n<decimal>",
            },
            "files": {name: {"bytes": len(data), "sha256": digest(data)}
                      for name, data in sorted(payload.items())},
        }
        if WINDOWS:
            del manifest["sourceSdkArtifact"]
            manifest["sourceBuild"] = source["buildTarget"]
            manifest["windowsImports"] = imports
            manifest["runner"]["stopStatusOption"] = "--stop-status"
            if windows_source() != source:
                raise ValueError("Windows source changed during packaging")
        payload["RUNNER.json"] = json_bytes(manifest)
        stem = PRODUCT + "-" + source["version"] + "-" + HOST
        archive_name = stem + ".tar.gz"
        manifest_name = stem + ".manifest.json"
        files = {archive_name: archive_bytes(payload)}
        manifest["artifact"] = artifact(archive_name, files[archive_name])
        files[manifest_name] = json_bytes(manifest)
        files[stem + ".sha256"] = "".join(digest(data) + "  " + name + "\n"
                                         for name, data in files.items()).encode()
        # Check the complete destination first, including orphaned sidecars.
        # The archive is the first atomic claim on this version/host. A writer
        # with different SDK bytes cannot replace it or install its sidecars.
        for name, data in files.items():
            existing_matches(output / name, data)
            (work / name).write_bytes(data)
        for name, data in files.items():
            try:
                os.link(work / name, output / name)
            except FileExistsError:
                if not existing_matches(output / name, data):
                    raise
    return output / archive_name


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--windows-build", action="store_true", help="Package this checkout's staged UCRT64 +em-interpreter")
    parser.add_argument("--objdump", default="objdump", help="UCRT64 objdump executable for Windows import checks")
    source.add_argument("--sdk", type=Path, help="Matching native SDK archive and adjacent .manifest.json")
    parser.add_argument("--output", type=Path, required=True, help="destination for runner archive, manifest and checksums")
    args = parser.parse_args()
    try:
        print(package(args.sdk, args.output, args.objdump))
    except (KeyError, TypeError, ValueError, OSError, EOFError, tarfile.TarError, subprocess.SubprocessError) as error:
        parser.exit(1, f"cannot package native EM runner: {error}\n")


if __name__ == "__main__":
    main()
