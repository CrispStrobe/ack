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
successful compilation removes its temporary files. It qualifies compilation
and linking only; runtime and extracted-package checks are separate gates.
Fault injection covers denied/full filesystems deterministically, while fresh
package qualification must still demonstrate successful compile/link after
relocation on each advertised host.
