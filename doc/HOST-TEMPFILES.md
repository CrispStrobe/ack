# Host temporary files

ACK's native driver and compiler stages need a writable temporary directory.
The directory must already exist and have enough space and file descriptors for
compilation. Set `TMPDIR` in the environment when the system default is unavailable:

```sh
mkdir -p "$PWD/ack-tmp"
export TMPDIR="$PWD/ack-tmp"
export ACKDIR="/path/to/extracted/ack"
"$ACKDIR/bin/ack" -mlinux386 -ansi -o hello examples/brickwright/smoke.c
```

The shared host helper selects the first **nonempty** value in this order:
`TMPDIR`, `TMP`, `temp`, `TEMP`. Its fallback is `/tmp` on POSIX hosts and the
current directory on Windows. This is a runtime environment choice. An empty
variable is skipped; an explicitly selected missing or unusable directory is
reported as an error rather than silently replaced by another location.

`sys_maketempfile()` creates an exclusive private file with mode `0600`, then
returns its allocated name. Callers own removal and freeing the name. Errors
such as `ENOENT`, `EACCES`, `ENOSPC`, `EMFILE`, and `EROFS` return immediately with
the original `errno`; only `EEXIST` collisions are retried, at most 128 attempts.
Every active caller checks failure and reports the selected directory and the
host error. Allocation, clock, and descriptor-close errors are also handled.

The machine assembler and EM assembler use `sys_tmpfile()` for seekable binary
scratch streams. It uses the same directory selection and exclusive creation,
and passes the open descriptor directly to `fdopen()`. On POSIX the name is
unlinked before the stream is returned. On Windows `O_TEMPORARY` removes the file
when the last descriptor closes. The assembler therefore no longer relies on
libc `tmpfile()` selecting a separate, inaccessible system directory. If the
host refuses unlink after successful creation, the helper reports that error;
the newly created private file can remain and may require manual cleanup once
the directory permissions are repaired. Both assemblers check their scratch
streams before rereading: the checked seek detects delayed buffered-write
failures, including a full filesystem, and preserves previously recorded stream
errors rather than clearing them through `rewind()`.

These changes do not change sandbox permissions. A path must still be writable
under the host's policy. Historical build-only helpers, including LLgen's
separate `mkstemp()` route, retain their own requirements. This document does not
claim every obsolete tool's temporary-file implementation has been modernized.

## Regression checks

Run the native deterministic fault-injection checks without installing ACK:

```sh
python3 scripts/test-host-tempfiles.py
python3 scripts/test-host-tempfiles.py --baseline-ref 7299d16ac08d4c4b1a2d5d827dd9b134886de247
```

The first command checks immediate failures, collision recovery and exhaustion,
cleanup, environment precedence, binary read/write/seek, and stream-construction
failures under UBSan. On glibc hosts, cookie streams additionally inject a full
filesystem during buffer flush and a pre-existing stream write error. It uses a directory inside `.obj/`; no full filesystem or
privileged permission changes are needed. The second also compiles the baseline
creator through the same injected `EACCES` oracle and verifies repeated retries.
An attempt cap in the oracle and a subprocess timeout keep the old failure
bounded. `--source` selects a different source tree. Use `--no-sanitize` only on
hosts without UBSan; the result labels that run as native rather than sanitized.

After building the Linux target compiler, also exercise the actual driver and
assembler using a temporary directory containing spaces:

```sh
python3 scripts/test-host-tempfiles.py --ack .obj/staging/bin/ack
```

That check links a small linux386 program at default optimization and `-O6`,
checks diagnostics for missing and non-directory `TMPDIR` paths, and checks that
successful compilation removes its temporary files. ACK deliberately retains
the object before linking, so all compiler calls also use the disposable test
directory as their working directory. This keeps normal object output out of
the source checkout and allows the strict package-source guard to remain in force.
It qualifies compilation
and linking only; runtime and extracted-package checks are separate gates.
Fault injection covers denied/full filesystems deterministically, while fresh
package qualification must still demonstrate successful compile/link after
relocation on each advertised host.

The release's runtime, frontend, and `err` checks apply the same working-directory
rule: retained objects belong in their per-case output or disposable directory.
The Brickwright smoke and BASIC checks already use disposable working directories.
The runtime workflow records Git's source status after the checks, including when
a preceding check fails, and rejects unexpected source edits or untracked files.
That guard prevents qualification helpers from silently blocking later strict
package creation; object files receive no exemption.

## Host subprocess arguments

Temporary names pass through the driver and optimizer's subprocess launcher.
That launcher must preserve each argument even when a directory contains
whitespace or punctuation. The Windows qualification of candidate `6994d7bd`
exposed a separate inherited defect: caret-escaping a space for `cmd.exe` did
not keep the resulting path in one argument for the child C runtime. The
frontend consequently received extra arguments and printed its usage diagnostic.
The [failed Windows job](https://github.com/CrispStrobe/ack/actions/runs/46317091582/job/141516364590)
retains that reproducer after the build, installer, decimal checks, and 21 native
temporary-file checks had passed.

The Windows launcher now invokes `_spawnvp(_P_WAIT, ...)` directly. It explicitly
selects the `.exe` program and encodes the child's arguments according to the
[C runtime's quote/backslash rules](https://learn.microsoft.com/en-us/cpp/c-language/parsing-c-command-line-arguments).
The [spawn API](https://learn.microsoft.com/en-us/cpp/c-runtime-library/spawn-wspawn-functions)
concatenates its argument strings, so this encoding is needed even without a
command shell. The inherited standard streams remain available to the child.
Windows exit codes are converted to the wait-status form that ACK's callers
expect, retaining a failure when a nonzero code has a zero low byte.

On POSIX hosts, each program and argument is enclosed in shell single quotes,
with literal quotes escaped between quoted segments. Empty arguments, tabs,
newlines, backslashes, dollar signs, and shell punctuation retain their values.
The system call's normal wait-status convention is preserved. Allocation or
process-creation failures print the program and host error and report failure.

Run the focused launcher checks with:

```sh
python3 scripts/test-host-subprocess.py
python3 scripts/test-host-subprocess.py --baseline-ref 7299d16ac08d4c4b1a2d5d827dd9b134886de247
```

These execute a real child and compare exact argument bytes, including an empty
argument and a 2 KiB argument to check the current runtime against the historical
1 KiB limit mentioned in the spawn documentation. They also check executable paths with spaces/punctuation,
inherited binary input/output, redirected stdout, exit codes, and missing
executables. POSIX runs separately compile the Windows branch against a spawn
shim and compare its encoder with Python's independent CRT encoder. That shim
checks the algorithm; the Windows CI run remains required for actual Windows
process behavior. Use `--no-sanitize` on Windows when UBSan is unavailable.

The compiler caller test retains its temporary directory containing spaces.
Its negative controls check both stdout and stderr because the inherited
`DEBUG` driver sends its diagnostics to stdout. They still require a nonzero
exit, a temporary-file error, and the selected directory in the diagnostic.
The Linux/macOS failures at candidate `6994d7bd` were assertions that inspected
only stderr; the corrected test directs any unexpected object output inside
its test directory and includes both captured streams and exit status in a
failure report. A corrected test is not a replacement for fresh CI evidence.
