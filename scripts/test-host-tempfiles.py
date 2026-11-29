#!/usr/bin/env python3
"""Check host temporary-file failures with deterministic syscall injection.

The tests never need an actually full disk or writable system temporary path.
Use --baseline-ref to also demonstrate the old non-collision retry defect.
The optional --ack check exercises a built compiler with real temporary paths.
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
static int fdopen_failure, unlink_failure, allocation_failure, last_fd = -1;
static char last_path[4096];
static int test_open(const char*, int, ...);
static int test_close(int);
static int test_clock_gettime(clockid_t, struct timespec*);
static void test_free(void*);
FILE* test_fdopen(int, const char*);
int test_unlink(const char*);
char* test_aprintf(const char*, ...);
#define open test_open
#define close test_close
#define clock_gettime test_clock_gettime
#define free test_free
#define fdopen test_fdopen
#define unlink test_unlink
#define aprintf test_aprintf
#include "maketempfile.c"
#undef open
#undef close
#undef clock_gettime
#undef free
#undef fdopen
#undef unlink
#undef aprintf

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
    last_fd = open(path, flags, mode);
    return last_fd;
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

FILE* test_fdopen(int fd, const char* mode)
{
    if (fdopen_failure)
    {
        errno = EMFILE;
        return NULL;
    }
    return fdopen(fd, mode);
}

int test_unlink(const char* name)
{
    if (unlink_failure)
    {
        errno = EACCES;
        return -1;
    }
    return unlink(name);
}

char* test_aprintf(const char* format, ...)
{
    char* result;
    int size;
    va_list args;
    if (allocation_failure)
    {
        errno = ERANGE;
        return NULL;
    }
    va_start(args, format);
    size = vsnprintf(NULL, 0, format, args) + 1;
    va_end(args);
    result = malloc(size);
    if (!result) return NULL;
    va_start(args, format);
    vsnprintf(result, size, format, args);
    va_end(args);
    return result;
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
    if (!strcmp(argv[1], "allocation")) allocation_failure = 1;
#ifdef CHECK_STREAMS
    if (!strcmp(argv[1], "stream") || !strcmp(argv[1], "stream-fdopen") ||
        !strcmp(argv[1], "stream-unlink") || !strcmp(argv[1], "stream-ENOSPC"))
    {
        FILE* fp;
        char bytes[] = { 0, 10, 13, 26, (char)255 }, copy[sizeof(bytes)];
        if (!strcmp(argv[1], "stream-fdopen")) fdopen_failure = 1;
        if (!strcmp(argv[1], "stream-unlink")) unlink_failure = 1;
        if (!strcmp(argv[1], "stream-ENOSPC")) failure = ENOSPC;
        fp = sys_tmpfile();
        if (fdopen_failure || failure)
        {
            int saved = errno;
            if (fp || saved != (failure ? failure : EMFILE)) return 20;
            if (access(last_path, F_OK) == 0) return 21;
            return 0;
        }
        if (unlink_failure)
        {
            int saved = errno;
            if (fp || saved != EACCES) return 22;
            if (fcntl(last_fd, F_GETFD) != -1 || errno != EBADF) return 23;
            unlink(last_path); /* The injected unlink failure left this path. */
            return 0;
        }
        if (!fp) return 24;
#if !defined(_WIN32) && !defined(WIN32)
        if (access(last_path, F_OK) == 0) return 25;
#endif
        if (fwrite(bytes, 1, sizeof(bytes), fp) != sizeof(bytes)) return 26;
        if (fseek(fp, 0, SEEK_SET)) return 27;
        if (fread(copy, 1, sizeof(copy), fp) != sizeof(copy)) return 28;
        if (memcmp(bytes, copy, sizeof(bytes))) return 29;
        if (fclose(fp)) return 30;
        return access(last_path, F_OK) != 0 ? 0 : 31;
    }
#endif
    name = sys_maketempfile("test", argv[2]);
    if (failure)
        return !name && errno == failure && calls == 1 ? 0 : 10;
    if (collisions == 200)
        return !name && errno == EEXIST && calls == 128 ? 0 : 11;
    if (clock_failure)
        return !name && errno == EIO && calls == 0 ? 0 : 12;
    if (allocation_failure)
        return !name && errno == ENOMEM && calls == 0 ? 0 : 19;
    if (close_failure)
    {
        int saved = errno;
        return !name && saved == EIO && access(last_path, F_OK) != 0 ? 0 : 13;
    }
    if (!name || calls != collisions + 1) return 14;
    if (stat(name, &st)) return 15;
#if !defined(_WIN32) && !defined(WIN32)
    if ((st.st_mode & 0777) != 0600) return 15;
#endif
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
    parser.add_argument("--no-sanitize", action="store_true", help="for hosts without UBSan")
    parser.add_argument("--ack", type=Path, help="also check a built native ACK driver")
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
                        "-DCHECK_STREAMS",
                        "-I" + str(include / "system"), "-I" + str(include / "data"),
                        str(source), str(include / "system/tmpdir.c"),
                        str(include / "data/astring.c"), "-o", str(exe)]
        if not args.no_sanitize:
            command[1:1] = ["-fsanitize=undefined", "-fno-sanitize-recover=all"]
        run(command, timeout=60)
        tempdir = work / "temporary files"
        tempdir.mkdir()
        env = {k: v for k, v in os.environ.items() if k not in ("TMPDIR", "TMP", "temp", "TEMP")}
        env["TMPDIR"] = str(tempdir)
        cases = ["EACCES", "ENOENT", "ENOSPC", "EMFILE", "EROFS", "EINTR",
                 "collisions", "exhausted", "close", "clock", "allocation", "ordinary",
                 "stream", "stream-fdopen", "stream-ENOSPC"]
        if os.name != "nt":
            cases.append("stream-unlink")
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
        print(f"ACK host temporary files: PASS ({checks} checks, "
              f"{'UBSan' if not args.no_sanitize else 'native'})", flush=True)
        if args.ack:
            ack = args.ack.resolve()
            env["ACKDIR"] = str(ack.parent.parent)
            fixture = work / "hello.c"
            fixture.write_text("int main(void) { return 0; }\n")
            for flags in ([], ["-O6"]):
                output = work / ("hello-o6" if flags else "hello")
                run([str(ack), "-mlinux386", "-ansi", *flags, "-o", str(output), str(fixture)],
                    env=env, timeout=120)
                if not output.is_file() or output.stat().st_size == 0:
                    raise RuntimeError("compiler did not produce a linked executable")
            # A missing directory must fail in the driver before a stage can run.
            for failing in (work / "missing", fixture):
                bad_env = dict(env, TMPDIR=str(failing))
                result = subprocess.run([str(ack), "-mlinux386", "-ansi", "-c", str(fixture)],
                                        env=bad_env, text=True, capture_output=True, timeout=10)
                if result.returncode == 0 or "cannot create temporary file" not in result.stderr:
                    raise RuntimeError(f"missing/non-directory TMPDIR did not fail clearly: {result.stderr}")
                if str(failing) not in result.stderr:
                    raise RuntimeError("temporary-file diagnostic omitted the selected path")
            if list(tempdir.iterdir()):
                raise RuntimeError(f"compiler left temporary files: {list(tempdir.iterdir())}")
            print("ACK driver: PASS (default/-O6 link; missing/non-directory failures)", flush=True)
        if args.baseline_ref:
            baseline = subprocess.run(["git", "show", f"{args.baseline_ref}:modules/src/system/maketempfile.c"],
                                      cwd=root, check=True, text=True, capture_output=True)
            (work / "maketempfile.c").write_text(baseline.stdout)
            oldexe = work / "tempfiles-before"
            oldcommand = [arg for arg in command[:-1] if arg != "-DCHECK_STREAMS"] + [str(oldexe)]
            run(oldcommand, timeout=60)
            run([str(oldexe), "EACCES", "dat"], env=env, expected=90)
            print(f"Baseline {args.baseline_ref}: non-EEXIST retry regression reproduced", flush=True)


if __name__ == "__main__":
    main()
