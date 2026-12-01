# PowerPC narrow stores — 1 December 2026

## Defect and repair

The combined Wasm restoration CI stopped at the Linux PowerPC Occam
`byte-width` control. Its downloaded executable reproduces exit status 91:
after storing the integer 19,999 into a byte, the generated code compares the
original full-width register against the expected truncated value 31.

PowerPC NCG described byte and halfword stores as identity `move` operations.
That also told the shared register cache that the full-width source register
equalled the stored memory value. Later byte and halfword loads could then be
omitted even though they must discard the high bits.

The PowerPC patterns now emit `stb`, `sth`, `stbx` and `sthx` directly for narrow
stores. Existing memory invalidation remains in place. Full-width stores and
the source register's value are preserved. The change covers direct locals,
statically enclosing locals, pointers, constant offsets and indexed addresses;
it is shared by the languages which use this backend.

## Controlled qualification

The [comparison receipt](audit/2026-12-01/ppc-narrow-stores/comparison.json)
records ten executed comparison cells. It rebuilds the original PowerPC
backend table from `ddb364accd3ab0a33c8cb8584dc388747de07d0f` in an isolated
directory. Both backend variants use identical driver, frontend, optimizer,
assembler, linker and target startup/runtime files; their hashes are checked
and retained. The receipt identifies the current source revision and dirty
state because this is a component qualification during integration.

| Source/control | Original table, `-O0` and `-O1` | Repaired table, `-O0` and `-O1` |
| --- | --- | --- |
| Existing Occam byte-store loop | Exit 91, no output | Exit 0, exactly `BYTE\n` |
| New raw-EM narrow-store regression | Exit 71, no output | Exit 0, no output |
| Deliberately wrong EM expectation | Not used | Exit 71, no output |

The raw-EM fixture checks byte and halfword truncation for eight exact values,
including negative values and signed extrema, across five addressing contexts:
direct local, pointer with constant offset, register-indexed pointer,
global-indexed pointer, and static-link access to an enclosing local. These are
80 independent value comparisons in each successful run. The altered expected
value must fail, so a no-op program or always-successful runner cannot satisfy
the gate.

The complete Linux PowerPC Occam suite then passes **48 controls**, including
both optimization settings, byte stores, arrays, channels, files, pipe flags,
terminal transitions and rejected source syntax. The
[compressed receipt](audit/2026-12-01/ppc-narrow-stores/occam-runtime.json.gz)
and [execution log](audit/2026-12-01/ppc-narrow-stores/occam-runtime.log) preserve
the exact tools, sources, output and artifacts. QEMU PowerPC 10.0.13 executed
these binaries. This establishes the scoped backend/runtime repair; final
native/Wasm package comparison and complete source integration have separate
gates.

## Reproduce the maintained gate

```sh
python3 scripts/test-occam-runtime.py \
  --staging .obj/wasm/native/staging --target linuxppc \
  --output .obj/ppc-narrow-store/occam-runtime
```

The gate compiles `tests/ppc/narrow-store.e` with both the correct and an
intentionally false expectation at `-O0` and `-O1`, before running the language
fixtures. The original source tables and all other build inputs remain in Git.
