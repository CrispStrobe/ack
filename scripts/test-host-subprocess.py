#!/usr/bin/env python3
"""Verify native launcher arguments, binary I/O, and child exit status.

On POSIX, also compile the Windows branch against a spawn shim and compare its
argument encoder byte-for-byte with Python's independent CRT encoder. Actual
Windows process launching and EM interpreter startup I/O are qualified by
running this script on Windows.
"""

import argparse
import os
from pathlib import Path
import shlex
import subprocess
import tempfile


LAUNCHER = r'''
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "system.h"
int main(int argc, char** argv)
{
    int status;
    int first = 1;
    if (argc < 2) return 2;
    if (!strcmp(argv[1], "--redirect"))
    {
        if (argc < 4 || !freopen(argv[2], "wb", stdout)) return 3;
        first = 3;
    }
    status = sys_system(argv[first], (const char* const*)(argv + first));
    fprintf(stderr, "launcher-status=%d\n", status);
    return 0;
}
'''

CHILD = r'''
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static int copy(FILE* input)
{
    int c;
    while ((c = getc(input)) != EOF)
        if (putchar(c) == EOF) return 4;
    return ferror(input) ? 5 : 0;
}

int em_int_main(int argc, char** argv)
{
    if (argc == 2 && !strncmp(argv[1], "--status=", 9))
        return atoi(argv[1] + 9);
    if (argc == 2 && !strcmp(argv[1], "--copy"))
        return copy(stdin);
    if (argc == 3 && !strcmp(argv[1], "--copy-file"))
    {
        FILE* input = fopen(argv[2], "r");
        if (!input) return 6;
        int result = copy(input);
        fclose(input);
        return result;
    }
    for (int i = 1; i < argc; i++)
    {
        const unsigned char* p = (const unsigned char*)argv[i];
        printf("%zu:", strlen(argv[i]));
        for (; *p; p++) printf("%02x", *p);
        putchar('\n');
    }
    return 0;
}
'''

WINDOWS_SHIM = r'''
#include <errno.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "syssystem.c"
intptr_t _spawnvp(int mode, const char* program, const char* const* argv)
{
    if (mode != _P_WAIT || strcmp(program, "C:\\Program Files\\tool.exe") ||
        strcmp(argv[0], "\"C:\\Program Files\\tool.exe\"")) exit(71);
    errno = ENOENT;
    return (intptr_t)strtol(getenv("MOCK_EXIT"), NULL, 10);
}
int main(int argc, char** argv)
{
    if (argc < 2) return 2;
    if (!strcmp(argv[1], "--spawn"))
    {
        const char* args[] = { "ignored", "", "a b", NULL };
        printf("%d\n", sys_system("C:/Program Files/tool", args));
        return 0;
    }
    for (int i = 1; i < argc; i++)
    {
        char* quoted = quote_argument(argv[i]);
        if (!quoted) return 3;
        for (const unsigned char* p = (unsigned char*)quoted; *p; p++)
            printf("%02x", *p);
        putchar('\n');
        free(quoted);
    }
    return 0;
}
'''

ARGUMENTS = [
    "plain", "two words", "two\twords", "", 'a"b', "a'b", "\\", "tail\\",
    "space tail\\", 'one\\"quote', 'two\\\\"quote', "^&|<>%!",
    "$ACK_ARG_LITERAL", "`printf substituted`", ";", "(parentheses)",
    "line\nbreak", "  ", "\t", "two\\\\", '"', '""', "ends \\\\", "x" * 2048,
]


def run(command, *, env=None, input=None, expected=0):
    result = subprocess.run(list(map(str, command)), env=env, input=input,
                            capture_output=True, timeout=30)
    if result.returncode != expected:
        raise RuntimeError(f"{command}: exit {result.returncode}\n"
                           f"stdout={result.stdout!r}\nstderr={result.stderr!r}")
    return result


def expected_arguments(arguments):
    return b"".join(str(len(arg.encode())).encode() + b":" + arg.encode().hex().encode() + b"\n"
                    for arg in arguments)


def status(result):
    marker = b"launcher-status="
    lines = [line for line in result.stderr.splitlines() if line.startswith(marker)]
    if len(lines) != 1:
        raise RuntimeError(f"missing launcher status: {result.stderr!r}")
    return int(lines[0][len(marker):])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--no-sanitize", action="store_true")
    parser.add_argument("--baseline-ref", help="also prove the former empty-argument failure")
    args = parser.parse_args()
    root = args.source.resolve()
    build = root / ".obj"
    build.mkdir(exist_ok=True)
    cc = shlex.split(os.environ.get("CC", "cc"))
    flags = ["-std=c99", "-g", "-O1", "-Wall", "-Wextra", "-Werror"]
    if not args.no_sanitize:
        flags += ["-fsanitize=undefined", "-fno-sanitize-recover=all"]
    include = root / "modules/src/system"
    interpreter = root / "util/int"
    with tempfile.TemporaryDirectory(prefix="host-subprocess-", dir=build) as temporary:
        work = Path(temporary)
        launch_source = work / "launcher.c"
        launch_source.write_text(LAUNCHER)
        child_source = work / "child.c"
        child_source.write_text(CHILD)
        suffix = ".exe" if os.name == "nt" else ""
        launch = work / ("launcher" + suffix)
        child = work / ("child" + suffix)
        compile_launcher = cc + flags + ["-I" + str(include), str(launch_source)]
        run(compile_launcher + [str(include / "syssystem.c"), "-o", str(launch)])
        run(cc + flags + ["-I" + str(interpreter), str(interpreter / "host/main.c"),
                          str(child_source), "-o", str(child)])
        env = dict(os.environ, ACK_ARG_LITERAL="expanded")
        # Keep argv boundary checks independent from executable path quoting.
        result = run([launch, child, *ARGUMENTS], env=env)
        if status(result) != 0 or result.stdout != expected_arguments(ARGUMENTS):
            raise RuntimeError(f"argument roundtrip failed: {result.stdout!r}\n{result.stderr!r}")
        path_cases = ["child with space", "child's name", "child&literal", "child%literal"]
        if os.name != "nt":
            path_cases += ["child\twith-tab", "child$literal", "child`literal"]
        for name in path_cases:
            moved = work / (name + suffix)
            moved.write_bytes(child.read_bytes())
            moved.chmod(child.stat().st_mode)
            result = run([launch, moved, "a b", ""], env=env)
            if status(result) != 0 or result.stdout != expected_arguments(["a b", ""]):
                raise RuntimeError(f"executable path failed: {name!r}\n{result.stderr!r}")
        payload = bytes(range(256)) * 3
        result = run([launch, child, "--copy"], input=payload)
        if status(result) != 0 or result.stdout != payload:
            raise RuntimeError("inherited input/output stream data changed")
        input_file = work / "binary input.dat"
        input_file.write_bytes(payload)
        result = run([launch, child, "--copy-file", input_file])
        if status(result) != 0 or result.stdout != payload:
            raise RuntimeError("default file translation changed the input")
        redirected = work / "redirected output.dat"
        result = run([launch, "--redirect", redirected, child, "--copy"], input=payload)
        if status(result) != 0 or result.stdout or redirected.read_bytes() != payload:
            raise RuntimeError("redirected stdout descriptor was not inherited")
        for child_status in (0, 7, 255, 256):
            result = run([launch, child, f"--status={child_status}"])
            expected_status = (child_status & 255) << 8
            if os.name == "nt" and child_status and expected_status == 0:
                expected_status = 1 << 8
            if status(result) != expected_status:
                raise RuntimeError(f"exit status lost: child={child_status}, encoded={status(result)}")
        result = run([launch, work / "missing-program"])
        if status(result) == 0 or len(result.stderr.splitlines()) < 2:
            raise RuntimeError("missing executable did not report a failure")
        print(f"ACK native subprocesses: PASS ({len(ARGUMENTS)} argument cases, "
              f"{len(path_cases)} executable paths, streams and files, exit status, missing program)", flush=True)
        if os.name != "nt":
            shim = work / "shim"
            shim.mkdir()
            (shim / "process.h").write_text(
                "#include <stdint.h>\n#define _P_WAIT 0\n"
                "intptr_t _spawnvp(int, const char*, const char* const*);\n")
            shim_source = shim / "check.c"
            shim_source.write_text(WINDOWS_SHIM)
            shim_exe = shim / "check"
            run(cc + flags + ["-DWIN32", "-I" + str(shim), "-I" + str(include),
                              str(shim_source), "-o", str(shim_exe)])
            result = run([shim_exe, *ARGUMENTS])
            actual = [bytes.fromhex(line.decode()).decode() for line in result.stdout.splitlines()]
            expected = [subprocess.list2cmdline([arg]) for arg in ARGUMENTS]
            if actual != expected:
                raise RuntimeError(f"Windows encoding differs from Python CRT reference:\n{actual!r}\n{expected!r}")
            for raw, encoded in ((0, 0), (7, 7 << 8), (256, 1 << 8), (-1, 127 << 8)):
                result = run([shim_exe, "--spawn"], env=dict(env, MOCK_EXIT=str(raw)))
                if int(result.stdout.strip()) != encoded:
                    raise RuntimeError("Windows status encoder lost failure")
            print(f"Windows launcher algorithm: PASS ({len(ARGUMENTS)} CRT reference cases; four status controls; .exe selection)", flush=True)
        if args.baseline_ref:
            baseline = subprocess.run(["git", "show", f"{args.baseline_ref}:modules/src/system/syssystem.c"],
                                      cwd=root, capture_output=True, text=True, check=True)
            old_source = work / "old-syssystem.c"
            old_source.write_text(baseline.stdout)
            old_launch = work / ("launcher-before" + suffix)
            run(compile_launcher + [str(old_source), "-o", str(old_launch)])
            old_child = child.with_suffix("") if os.name == "nt" else child
            old_result = run([old_launch, old_child, ""])
            if status(old_result) != 0 or old_result.stdout != b"":
                raise RuntimeError("baseline control did not reproduce the expected dropped argument: "
                                   f"{old_result.stdout!r}, {old_result.stderr!r}")
            print(f"Baseline {args.baseline_ref}: empty argument was lost (regression reproduced)", flush=True)


if __name__ == "__main__":
    main()
