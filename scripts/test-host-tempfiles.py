#!/usr/bin/env python3
"""Check host temporary-file failures with deterministic syscall injection.

The tests never need an actually full disk or writable system temporary path.
Use --baseline-ref to also demonstrate the old non-collision retry defect.
Optional --ack exercises a built compiler through real missing/unwritable paths.
"""

import argparse
import os
from pathlib import Path
import shlex
import subprocess
import tempfile


HARNESS = r'''
#define _POSIX_C_SOURCE 200809L
#include <errno.h>
#include <fcntl.h>
#include <stdarg.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <time.h>
#include <unistd.h>

static int calls, failure, collisions, close_failure, clock_failure;
static char last_path[4096];
static int test_open(const char*, int, ...);
static int test_close(int);
static int test_clock_gettime(clockid_t, struct timespec*);
static void test_free(void*);
#define open test_open
#define close test_close
#define clock_gettime test_clock_gettime
#define free test_free
#include "maketempfile.c"
#undef open
#undef close
#undef clock_gettime
#undef free

static int test_open(const char* path, int flags, ...)
{
    va_list ap;
    mode_t mode;
    calls++;
    if ((failure && calls > 8) || calls > 200)
    {
        fputs("non-terminating temporary-file retry reproduced\n", stderr);
        exit(90);
    }
    if ((flags & (O_CREAT|O_EXCL|O_RDWR)) != (O_CREAT|O_EXCL|O_RDWR))
        exit(91);
    va_start(ap, flags);
    mode = va_arg(ap, int);
    va_end(ap);
    if (mode != 0600) exit(92);
    snprintf(last_path, sizeof(last_path), "%s", path);
    if (failure || calls <= collisions)
    {
        errno = failure ? failure : EEXIST;
        return -1;
    }
    return open(path, flags, mode);
}

static int test_close(int fd)
{
    int result = close(fd);
    if (close_failure)
    {
        errno = EIO;
        return -1;
    }
    return result;
}

static int test_clock_gettime(clockid_t id, struct timespec* ts)
{
    if (clock_failure)
    {
        errno = EIO;
        return -1;
    }
    return clock_gettime(id, ts);
}

static void test_free(void* p)
{
    free(p);
    /* Simulate a cleanup operation clobbering errno. */
    errno = EDOM;
}

int main(int argc, char** argv)
{
    char* name;
    struct stat st;
    if (argc != 3) return 2;
    if (!strcmp(argv[1], "directory"))
        return strcmp(sys_gettmpdir(), argv[2]) ? 3 : 0;
    if (!strcmp(argv[1], "EACCES")) failure = EACCES;
    if (!strcmp(argv[1], "ENOENT")) failure = ENOENT;
    if (!strcmp(argv[1], "ENOSPC")) failure = ENOSPC;
    if (!strcmp(argv[1], "EMFILE")) failure = EMFILE;
    if (!strcmp(argv[1], "EROFS")) failure = EROFS;
    if (!strcmp(argv[1], "EINTR")) failure = EINTR;
    if (!strcmp(argv[1], "collisions")) collisions = 2;
    if (!strcmp(argv[1], "exhausted")) collisions = 200;
    if (!strcmp(argv[1], "close")) close_failure = 1;
    if (!strcmp(argv[1], "clock")) clock_failure = 1;
    name = sys_maketempfile("test", argv[2]);
    if (failure)
        return !name && errno == failure && calls == 1 ? 0 : 10;
    if (collisions == 200)
        return !name && errno == EEXIST && calls == 128 ? 0 : 11;
    if (clock_failure)
        return !name && errno == EIO && calls == 0 ? 0 : 12;
    if (close_failure)
    {
        int saved = errno;
        return !name && saved == EIO && access(last_path, F_OK) != 0 ? 0 : 13;
    }
    if (!name || calls != collisions + 1) return 14;
    if (stat(name, &st) || (st.st_mode & 0777) != 0600) return 15;
    if (strncmp(name, sys_gettmpdir(), strlen(sys_gettmpdir()))) return 16;
    if (strcmp(name + strlen(name) - strlen(argv[2]), argv[2])) return 17;
    if (unlink(name)) return 18;
    free(name);
    return 0;
}
'''


def run(command, *, env=None, expected=0, timeout=15):
    result = subprocess.run(command, env=env, text=True, capture_output=True,
                            timeout=timeout)
    if result.returncode != expected:
        raise RuntimeError(f"{command}: exit {result.returncode}, expected {expected}\n"
                           f"{result.stdout}{result.stderr}")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--baseline-ref")
    args = parser.parse_args()
    root = args.source.resolve()
    build = root / ".obj"
    build.mkdir(exist_ok=True)
    cc = shlex.split(os.environ.get("CC", "cc"))
    checks = 0
    with tempfile.TemporaryDirectory(prefix="host-tempfiles-", dir=build) as temporary:
        work = Path(temporary)
        include = root / "modules/src"
        source = work / "harness.c"
        source.write_text(HARNESS)
        exe = work / "tempfiles"
        command = cc + ["-std=c99", "-g", "-O1", "-Wall", "-Wextra", "-Werror",
                        "-fsanitize=undefined", "-fno-sanitize-recover=all",
                        "-I" + str(include / "system"), "-I" + str(include / "data"),
                        str(source), str(include / "system/tmpdir.c"),
                        str(include / "data/astring.c"), "-o", str(exe)]
        run(command, timeout=60)
        tempdir = work / "temporary files"
        tempdir.mkdir()
        env = {k: v for k, v in os.environ.items() if k not in ("TMPDIR", "TMP", "temp", "TEMP")}
        env["TMPDIR"] = str(tempdir)
        cases = ["EACCES", "ENOENT", "ENOSPC", "EMFILE", "EROFS", "EINTR",
                 "collisions", "exhausted", "close", "clock", "ordinary"]
        for case in cases:
            run([str(exe), case, "dat"], env=env)
            checks += 1
        for suffix in ("", ".s", "o"):
            run([str(exe), "ordinary", suffix], env=env)
            checks += 1
        if list(tempdir.iterdir()):
            raise RuntimeError("temporary-file test leaked a named file")
        for chosen in ("TMPDIR", "TMP", "temp", "TEMP"):
            directory_env = {k: v for k, v in env.items() if k not in ("TMPDIR", "TMP", "temp", "TEMP")}
            for key in ("TMPDIR", "TMP", "temp", "TEMP"):
                directory_env[key] = "" if key != chosen else str(tempdir)
            run([str(exe), "directory", str(tempdir)], env=directory_env)
            checks += 1
        print(f"ACK host temporary files: PASS ({checks} checks, UBSan)", flush=True)
        if args.baseline_ref:
            baseline = subprocess.run(["git", "show", f"{args.baseline_ref}:modules/src/system/maketempfile.c"],
                                      cwd=root, check=True, text=True, capture_output=True)
            (work / "maketempfile.c").write_text(baseline.stdout)
            oldexe = work / "tempfiles-before"
            oldcommand = command[:-1] + [str(oldexe)]
            run(oldcommand, timeout=60)
            run([str(oldexe), "EACCES", "dat"], env=env, expected=90)
            print(f"Baseline {args.baseline_ref}: non-EEXIST retry regression reproduced", flush=True)


if __name__ == "__main__":
    main()
