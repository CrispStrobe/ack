# Checking host compiler diagnostics

The Linux C/C++ job checks the hand-written C files in `util/ego/il` and
`lang/cem/cpp.ansi`. The slower [static analysis job](../.github/workflows/host-analysis.yml)
runs on manual dispatch or when a maintainer adds `ci:analyze` to a PR.
It builds only the two components and their dependencies.

To reproduce from the repository root on a Linux build host with GCC,
Clang, libconfig and the [usual native prerequisites](../README.md), run

```sh
make util/ego/+il lang/cem/cpp.ansi/+cpp.ansi
python3 scripts/check-host-diagnostics.py
python3 scripts/check-host-diagnostics.py --analyze
```

The [check](../scripts/check-host-diagnostics.py) takes the defines, include
paths and generated headers from ACK's native build. It discards object
output and leaves the staged binaries alone. Missing or duplicate native
commands fail the check. Generated C files are outside the inventory.

Each compiler also checks a temporary copy of `il3_subst.c` with the
HP-1 initializer removed. It must reject the use of `lab` under the selected
diagnostic. A compiler crash or a missing header cannot satisfy this test.
If the declaration changes, update the mutation with it.

## Initial inventory

Linux x86-64, 10 inliner and 16 preprocessor translation units,
[baseline](https://github.com/CrispStrobe/ack/commit/a385fb53475934ea30a341c9b67420ff4e56c417)
and [HP-1](https://github.com/CrispStrobe/ack/commit/54a9b9734173e0af4a14d6abed84ffc9d02cacc3).

| Compiler | Flags appended to the native command | Baseline failure | After HP-1 |
| --- | --- | --- | --- |
| GCC 14.2 | `-O2 -Werror=uninitialized -Werror=maybe-uninitialized` | `lab` at the call to `modify` | 26 pass |
| Clang 19.1.7, frontend via libclang | `-O2 -Werror=uninitialized -Werror=sometimes-uninitialized` | `lab` on the false branch | 26 pass |
| GCC 14.2 | `-O0 -fanalyzer -Werror=analyzer-use-of-uninitialized-value` | `lab` at the call to `modify` | 26 pass |

CI invokes the Clang driver directly. The artifacts contain the revision,
compiler versions, flags, source hashes, results and per-file diagnostic
logs under `.obj/host-diagnostics/<revision>/`. Preserve the matching source
when reproducing a local build with uncommitted changes.

Only the listed initialization warnings are promoted. There are no individual
file exemptions. The local Clang run also reported a constant conversion
for EGO's internal label opcode. GCC's analyzer reported allocation, lifetime,
input-buffer and loop diagnostics in the preprocessor and its shared headers.
These remain visible in the logs for separate review. A pass here makes no
claim about those other categories. The [HP-3 review](HOST-INITIALIZATION-REVIEW.md)
identified no additional uninitialized reads requiring a wider file list.

## ANSI C diagnostics on EM targets

The Apple Silicon [package check](https://github.com/CrispStrobe/ack/actions/runs/48968321929/job/150613115757)
ran all 16 examples successfully, but the driver printed
`warning, No definition for LIB` to stdout on all four C builds.
The EM22, EM24, EM44 and EMVM descriptors assigned an unused `C_LIB`
value when they saw `-ansi`. They already select `c-ansi.m` and `libc.a`
directly. Removing the obsolete mapping preserves those inputs.

Run `python3 scripts/test-cpp-warning.py --staging .obj/staging` after
a Linux build. The [driver test](../scripts/test-cpp-warning.py) checks
that the requested preprocessor warnings still appear on stderr and
successful EM compiles leave stdout empty. It also compares the linked
C images with and without `-ansi` at the default optimization and `-O6`.
