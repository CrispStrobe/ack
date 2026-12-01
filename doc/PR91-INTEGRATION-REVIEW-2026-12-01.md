# Small-board Pascal integration review — 1 December 2026

## Source and qualification boundaries

[PR #91](https://github.com/CrispStrobe/ack/pull/91), initially reviewed at
`2e366189fe13b0f750972bcfa2cfdd7d5a00175d`, adds a flatter Pascal output path
and changes the memory layout of STC89/STC15W. Main subsequently contains the
work at `27f8d568196c9b5caaf520f7d843dfbf6c7d3ae9`; this continuation reconciles
that main with the existing 148-pair Wasm candidate.

The [complete earlier package qualification](WASM-COMPLETION-2026-12-01.md#verified-complete-package-4d9cb494)
belongs to `4d9cb494d1d25df07d953166878eba021f4c4895`. The later `1c7f7ddd`
merge changes only two documentation files and the 8051 assembler test, with
all compiler/runtime/package inputs unchanged. PR #91 crosses that boundary:
its runtime, platform configuration and generated boot inputs change target
artifacts and need fresh native/Wasm and CPU-execution qualification.

## Changes to preserve

| Change | Intended effect | Qualification requirement |
| --- | --- | --- |
| `ACKCONF_PC_FLATWRITE` for i51 | `_wrs`/`_wsi` avoid extra string-output call frames | Pascal string/integer output, spacing, buffer boundaries and diagnostics |
| Per-platform `.stkgap` | Keep a 16-byte heap/stack gap on STC89/STC15W and 32 bytes elsewhere | Ordinary calls, heap checks and the constrained-language fixtures |
| One-byte small-board Pascal buffers | Reduce the static records for input/output | Compiler and runtime buffer agreement plus actual output |
| Pascal hello in the example runner | Exercise the real compiled image on all five profiles | Exact expected console bytes and termination status |
| Compile examples by their bare filename | Avoid embedding an unnecessary long pathname in scarce target RAM | Preserve input-file identity while checking the resulting images |

The older Wasm candidate already had working self-checking integer profiles for
all six advertised languages on the two small parts. PR #91 therefore expands
Pascal console capacity; it does not supply a previously absent language route.
The 148-pair count is unchanged.

## Interrupt reserve regression

PR #91 also reduces the small parts' interrupt EM-stack reservation from 32 to
16 bytes. That reservation protects an interrupted program's live stack.
The existing small interrupt smoke fixture does not establish that a larger,
otherwise supported interrupt frame remains within the reserved area.

A [focused component comparison](audit/2026-12-01/pr91-isr/index.json) uses the
retained native `1c7f7ddd` compiler
and runtime and changes **only `boot.o`** to the incoming generated boot code.
A real Timer0 ISR touches a volatile 24-byte local array. Its assembly calls
`.prop` with 28 bytes of locals/register-pool space; `.pro` adds the four-byte
saved-frame header. The interrupted main program checks its address-taken
`argc`, `argv` and `envp` arguments as sentinels. Exit byte 75 identifies a
changed `envp`. This distinguishes silent caller corruption from successful
interrupt entry/return.

| Profile and optimization | Retained 32-byte reserve | Incoming 16-byte reserve | Repaired 32-byte reserve |
| --- | --- | --- | --- |
| STC89, O0 | Exit byte `00` | Exit byte `4B` (75), caller sentinel changed | Exit byte `00` |
| STC89, O1 | Exit byte `00` | Exit byte `4B` (75), caller sentinel changed | Exit byte `00` |
| STC15W, O0 | Exit byte `00` | Exit byte `4B` (75), caller sentinel changed | Exit byte `00` |
| STC15W, O1 | Exit byte `00` | Exit byte `4B` (75), caller sentinel changed | Exit byte `00` |

The scoped repair, first committed as `ea9a4d3094b9927f120ad9a964d288a158990bbb`,
restores the 32-byte interrupt reservation while preserving
the new Pascal write path, one-byte buffers and 16-byte heap/stack gap. The
interrupt reservation and the heap gap serve different purposes and must not
be reduced as a single capacity adjustment. PR #91's earlier 36/6-byte Pascal
spare-stack figures describe its original memory layout; they cannot be
transferred to the corrected layout without measurement.

The retained and repaired boot-object configurations each pass all 40 controls.
The incoming configuration passes 36 and fails exactly the four positive
interrupt cells above. The preserved reports include expected-error controls;
those are counted as controls, not successful program executions. All three
installations' file inventories are checked: only the two small-board `boot.o`
files differ from the retained installation.

The regression is `tests/i51/interrupt-stack.c`, exercised by
`scripts/test-i51-interrupt-stack.py`. The
[artifact bundle](audit/2026-12-01/pr91-isr/artifacts.zip) retains generated
source/assembly/images, exact UART bytes and boot sources alongside the
compressed baseline, incoming and repaired reports. Its SHA-256 is
`f2536f95c9f45fae52d179a658efcb9722121aea0ca030694a25c1f56a7ef630`.

```sh
python3 scripts/test-i51-interrupt-stack.py \
  --staging <installation> --emu8051-run <pinned-runner> --output <receipt-dir>
```

## Integration gate

The independent component comparison is followed by a clean canonical build at
`4cfe2bbb8980a21c8b01531c97918dfff01c16a4`. Its
[fresh native receipts](audit/2026-12-01/wasm-recovery/current-native/manifest.json)
pass 40 interrupt controls, 18 Pascal output cases including minimum integers,
104 small-board runtime controls and 15 examples across the five i51 platforms.
The source, complete installed tree and runner remain unchanged across those
checks. These are native CPU/emulator results, distinct from hosted comparisons.

- [x] Preserve the old/new/incorrect-expectation receipts and reproduce the
  repaired interrupt case on both small parts at O0/O1.
- [x] Run Pascal examples and buffer/output controls, including the expanded
  18-case Pascal output gate, plus the constrained Fortran/Occam/Modula-2/BASIC
  runtime gates on the complete native build.
- [x] Rebuild the canonical package from a clean saved source and compare all
  148 language/platform pairs in native and Node: 592 compilations per host,
  592 native-byte matches, 408 checked target executions per host and 184
  explicit unexecuted cells. Every advertised i51 fixture executes; all
  75 native/Wasm i51 assembly comparisons pass.
- [ ] Complete the five i51 platform suites and all applicable final CI gates
  for the closing source, preserving named memory exclusions separately.
- [ ] Complete the browser/editor/embedding/CP-M/offline gates, applicable
  native CI and independent downloaded-artifact verification before delivery.

The [recovery closeout](WASM-RECOVERY-2026-12-01.md) records the current package
identities and remaining remote/browser gate. No physical-board or general
interrupt-nesting claim follows from the bounded Timer0 control.
