# i51 volatile setjmp review — 3 December 2026

Current combined-source qualification and delivery are recorded in the
[4 December continuation](EM64-QUALIFICATION-2026-12-04.md). The observations
below retain their original source, run and artifact identities.

## Follow-up execution qualification

The restored execution environment now supplies an actual before/after gate
at repair source `b215e92cc0cce317ff869a13d366da1a9bcb7e85`, tree
`6061053d93bc2147804d7acb6f77fe0280b195cb`, with no tracked source changes.
The [retained receipt](audit/2026-12-03/i51-volatile-setjmp/qualification.json)
records all commands, outputs, image hashes and runner identity.

| Target | Original backend: regression failures | Repaired backend: passes | Nonvolatile control runs | Identical control-image pairs |
| --- | ---: | ---: | ---: | ---: |
| stc12 | 4/4 | 4/4 | 8/8 | 4/4 |
| stc15 | 4/4 | 4/4 | 8/8 | 4/4 |
| stc89 | 4/4 | 4/4 | 8/8 | 4/4 |
| stc15w | 4/4 | 4/4 | 8/8 | 4/4 |
| mcs51 | 4/4 | 4/4 | 8/8 | 4/4 |

Each target ran `-O0`, `-O`, `-O2` and `-O3` through the pinned
`emu8051-stc` revision `df59238dbd557083b1270a1f8d615099431b722a`.
Every original regression cell reports all three failed assertions (signed
word, unsigned word and pointer); all twenty repaired cells pass. All forty
nonvolatile control runs pass, and the twenty before/after control-image pairs
are byte-identical. The existing larger
[`hot.c` checks](audit/2026-12-03/i51-volatile-setjmp/hot-qualification.json)
also pass on stc12, stc15 and mcs51; its existing small-board exclusions remain.

This is a controlled backend comparison. The frontend, optimizer, assembler,
linker, startup and runtime libraries were freshly built from the repair
source and held identical between the two staging trees. The original backend
was rebuilt from PR #148's source using the same EM support libraries. A
complete staging comparison verifies that only the five backend executable
paths differ. It is not a second full build of every original-revision stage.
The [evidence directory](audit/2026-12-03/i51-volatile-setjmp/README.md)
preserves the firmware bytes, both backend binaries, runner, fixture sources,
runnable comparison harness and build-failure history.

The initial failed diagnostic described below remains historical. This local
execution gate does not replace the required hosted native/Wasm qualification
or establish physical-board execution.

## Source and finding

This review concerns PR [#148](https://github.com/CrispStrobe/ack/pull/148)
at source `86472a9116c6750db79524a144ba7e86c5a5f254`.

The new `pool_plan` path synthesizes variable-pool candidates for word
arguments in procedures that call `__setjmp` and have no frontend register
messages. It does not distinguish volatile arguments. The accompanying
`longjmp` implementation restores the complete pool from the saved
`jmp_buf`. A modified volatile automatic must retain its changed value
after `longjmp`; restoring the old pool value violates that requirement.

## Minimal diagnostic

The following source was processed locally before the execution environment
became unavailable:

```c
#include <setjmp.h>
static jmp_buf env;
int target(volatile int x) {
  if (setjmp(env) == 0) {
    x = 9;
    if (x != 9) return -1;
    longjmp(env, 1);
  }
  return x;
}
int main(void) { return target(5) != 9; }
```

The diagnostic used a freshly compiled i51 backend from the candidate source
and retained native frontend, optimizer and EM support libraries. The C
source was emitted as compact EM with `-mem22 -D__i51 -O -c.m` and the
candidate's ANSI headers, then passed to that i51 backend. This is a
code-generation diagnostic, not a clean end-to-end compiler or runtime
qualification. The retained frontend and support libraries were not rebuilt
or independently source-qualified during this review.

The emitted assembly placed argument `x` at pool addresses
`0x40` and `0x41` in the function prologue:

```asm
_target:
    mov r1,#2
    mov dptr,#2
    lcall .prop
    mov dptr,#4
    lcall .lbadd
    movx a,@dptr
    mov 0x40,a
    inc dptr
    movx a,@dptr
    mov 0x41,a
```

After `__setjmp`, the first-return path wrote the new value there:

```asm
    mov 0x40,#9
    mov 0x41,#0
```

The resumed-return path loaded those same pool bytes:

```asm
.I1_4:
    mov r6,0x40
    mov r7,0x41
```

At the save point these bytes contain the argument 5.
The candidate's `_longjmp` restores all sixteen saved bytes at
`POOL..POOL+15`, including those two bytes, before resuming the function.
The generated path therefore returns the saved 5 instead of the required 9.

At this initial diagnostic checkpoint no emulated execution was completed:
the local execution environment failed before a runner could be prepared.
The later before/after execution gate above supersedes that temporary
limitation while preserving the original diagnostic boundary.

## Bounded repair

The repair leaves arguments in their EM frame when the synthetic
`sj && !nc` candidate path encounters `op_nop`. The C frontend uses that
instruction as its volatile-read barrier. The synthesized list has no
per-variable qualifiers, so proximity to one particular load is insufficient
to infer which argument can safely be restored from a saved pool.

The guard affects this inferred setjmp candidate path only. Normal frontend
register candidates, setjmp functions without the barrier, non-local goto
handling, coroutine handling and all other i51 optimizations retain their
existing paths.

The new `mach/i51/tests/setjmpvolatile.c` checks modified volatile signed
word, unsigned word and pointer parameters. Each retains at least three
accesses to the parameter (assignment, value check and resumed read), so the
old pool allocator's use threshold cannot accidentally hide the defect.
The existing i51 suite discovers this file for each of its five platform runs;
no new capacity exclusion is introduced.

## Qualification still required

The bounded local gate above is complete, including all five emulated
platforms and all four supported optimization settings. Fresh hosted native
and Wasm qualification of the changed source, with actual checkout and
artifact identities, remains necessary before integration. Earlier PR #148
passes do not qualify the repaired backend or new fixture.


### Hosted progress at the repair source

At 21:59:44 CET on 3 December, Linux, numerical push, both consumer modes and
Windows have passed for production source `b215e92`. Mac job `144567320432`
is still queued, and full Wasm run `47194037314` is executing the four-host
matrix without a failed step at that observation. Integration remains pending.

The [retained Windows audit](audit/2026-12-03/i51-volatile-setjmp/hosted-b215/README.md)
binds successful job `144567321088` to actual checkout
`5a30f8e377aac62df5bcdbce6ca5ab4f60af6a1e`, parents `86472a911` and
`b215e92`, tree `6061053d93bc2147804d7acb6f77fe0280b195cb`, identical to the
repair source. All 9,643 tracked entries match Git: 9,635 regular-file hashes
and eight symlink targets. The audit rehashes 562 retained source records and
checks 90 source cells, 37 comparisons and 18 padding controls. The original
raw dirty state is preserved: its sole untracked `ack-setup.exe` matches the
packaged installer bytes and checksums. This does not establish installation
or a native Windows full-interpreter port.

The raw diagnostics ZIP, auditor, installer manifest and digest receipt are
retained. Installer archive identity is recorded without retaining the large
installer binary here. These gates qualify the separate repair source only;
combined W64 `333e3903` and EM64 `bd8bdd8c` retain their own required checks.
