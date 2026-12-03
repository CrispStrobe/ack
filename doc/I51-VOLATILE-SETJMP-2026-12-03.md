# i51 volatile setjmp review — 3 December 2026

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

No emulated execution of this diagnostic was completed. The local execution
environment failed before a runner could be prepared; no before/after runtime
pass is claimed.

## Bounded repair

The proposed change leaves arguments in their EM frame when the synthetic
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

The repair and new fixture were prepared after the environment failure and
have not been compiled or executed locally. Require fresh native and Wasm
qualification of the changed source, actual five-platform execution of the
regression, and retained source/artifact identities before integration.
The existing `hot.c` fixture continues to cover the intended nonvolatile
setjmp pool optimization. The volatile cases should also be checked through
the supported optimizer levels before claiming the complete optimized route.
