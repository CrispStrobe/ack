# Native Algol 68 frontend restoration checkpoint

The actual bundled Algol 68S frontend now builds and executes on Linux i386.
It accepts a small Algol 68 source and emits 346 bytes of compact EM with no
source error in its listing. This is a frontend milestone: the target Algol
runtime has not yet been restored or linked, so no complete native or Wasm
language route is advertised.

## Repairs and independent controls

The initial [bootstrap probe](A68-BOOTSTRAP-PROBE-2026-11-30.md) stopped while
CPEM compiled the relocation comparator. Minimization isolated a constant-set
generator bug in `lang/a68s/cpem/cpem.p`: `setcode` doubled a byte-sized bit
weight from 128 to 256 on its final iteration. The emitted value remains in
0..255, but that intermediate violates its declared subrange. The repaired
intermediate is an integer; it is not truncated or clamped. The missing
semicolon after `HOFFSET` in `aem/cmpdum.p` is also restored.

The set fixture independently checks sparse members at byte boundaries and
the top element 255, their count and sum, the full 256-element set, one full
low byte and the empty set. A deliberately wrong expected count must produce
the specific failure text. Both the earlier native Pascal compiler and the
recovered PR #69 compiler successfully bootstrap the repaired CPEM.

The historical image format has a second concrete requirement: allocated
objects must have no hidden allocator headers. Its comparator identifies
pointers by shifting an entire initialized heap by exactly eight bytes and
comparing the two byte layouts. Current malloc-backed Pascal NEW gives
different heap lengths and internal layouts, so it cannot produce that image
format unchanged.

The scoped [probe heap](../tests/a68-bootstrap/heap.c) implements real sized
allocation and reclamation. It allocates from a bounded arena, stores free-list
metadata only in released objects, splits reusable blocks and coalesces
adjacent free blocks. The allocator checks range, alignment, overlap and size
on disposal, and reports genuine heap exhaustion. It is not installed into
`libpascal`; only the generated A68 compiler/init modules use it. Its 8 MiB
arena is a native-host probe configuration, not a measured EM22/Wasm capacity.

[Independent controls](../tests/a68-bootstrap/heap-controls.c) run with a
512-byte arena at both `-O0` and `-O1`. They verify exact block reuse,
coalescence, nulling after disposal, payload storage and 1,000 allocation/free
cycles that could not fit without reclamation. Separate processes check
double free, interior pointers, pointers outside the arena, an oversized
disposal and actual exhaustion. All ten negative processes report the
expected trap category rather than returning success.

An independent i386 backend repair was used for the final receipt because
dynamic `inn 4` previously masked large indices modulo 32. The native code
generator, PR #69 Pascal compiler and existing staging libraries are all
hashed in the receipt. This is explicitly a mixed-tool component experiment,
not qualification of an otherwise unchanged installed release.

## Initialization and frontend execution

All five original initialization passes execute twice, consume the prior
pass's image where required, and run the actual Pascal `cmpdum` comparator.
The two dumps have matching global/heap lengths, heap bases displaced by
eight bytes, and image masks consisting only of zero or eight. Each image has
actual relocatable pointers:

| Pass | Global bytes | Heap bytes | Relocation image bytes | Pointer masks |
|---|---:|---:|---:|---:|
| 1 | 18,432 | 2,480 | 41,832 | 136 |
| 2 | 18,432 | 3,848 | 44,568 | 283 |
| 3 | 18,432 | 14,008 | 64,888 | 1,138 |
| 4 | 18,432 | 20,936 | 78,744 | 1,855 |
| 5 | 18,432 | 20,944 | 78,760 | 1,855 |

The actual compiler then links nine tailored Pascal modules and the original
`pcalls.e`/`getaddr.e` wrappers. It reads the final image and compiles:

```text
.PR POINT .PR
.BEGIN PRINT(("ACK Algol 68", NEWLINE)) .END
```

The compiler exits zero, its listing contains the source without an error,
and the resulting compact EM is 346 bytes. The message above is **not yet
program output**: the emitted Algol program still needs its target runtime,
linking and execution. This distinction also applies to the absence of
Wasm/native artifact comparisons for Algol 68 at this stage.

## Reproduction and next boundary

Use [the probe script](../scripts/probe-a68-bootstrap.py) with the native
staging/header/runner arguments documented in the initial report and add
`--full-frontend`. `--full-init` stops after image generation. Optional
`--pascal-compiler` and `--backend` select independent bootstrap tools without
changing the supplied staging tree. All transformations and artifacts stay
under the requested output directory.

The [source/tool-bound receipt](audit/2026-11-30/a68-frontend/qualification.json.gz)
and [digest index](audit/2026-11-30/a68-frontend/index.json) preserve this
checkpoint. The next concrete native work is the target runtime: its
historical tailored Pascal/C/EM objects, frame and file layouts, entry points,
transput, collection and math dependencies. The hosted stage additionally
needs a suitable EM interpreter with arguments and real virtual-file support,
and a capacity measurement for this actual frontend. CPEM's small EM22 image
is not evidence that the full Algol frontend fits that interpreter.
