# Wasm recovery closeout — 1 December 2026

## Current result and remaining gate

The interrupted qualification of source `4d9cb494` is recovered and independently
verified. The later PR #91 runtime integration and interrupt-reserve repair are
rebuilt at clean source `4cfe2bbb8980a21c8b01531c97918dfff01c16a4`.
That fresh package passes the complete native/Node matrix and the focused
native gates below. **Final remote CI, browser qualification and guarded
main/default delivery remain open.**

The closing reconciliation incorporates main's PR #92 documentation and the
updated PR #63 ancestry. Relative to `4cfe2bbb`, its file changes are confined
to documentation and retained evidence. Compiler, runtime, platform, builder,
workflow, fixture and harness inputs stay at the measured frozen revision.

## Keep the evidence boundaries separate

| Source or review | Recorded result |
| --- | --- |
| `4d9cb494` | Complete earlier native, Node and three-browser qualification; downloaded CI artifact independently audited |
| PR #91 component comparison | Retained and repaired interrupt configurations pass 40 controls each; incoming 16-byte reserve fails four caller-preservation cases |
| `4cfe2bbb` | Fresh canonical package: native/Node matrices and targeted native runtime/interrupt gates pass |
| Closing documentation reconciliation | Integrates main through `ce51d6d6` and PR #63 through `573334e4`; final remote/browser gate pending |

The [complete earlier report](WASM-COMPLETION-2026-12-01.md#verified-complete-package-4d9cb494)
and [recovered artifact audit](audit/2026-12-01/wasm-recovery/artifact-audit.json)
retain their original source, package and test counts. Their results are not
relabeled as tests of the changed PR #91 runtime or the closing commit.

## Fresh package at 4cfe2bbb

| Identity | Value |
| --- | --- |
| Source commit | `4cfe2bbb8980a21c8b01531c97918dfff01c16a4` |
| Source Git tree | `ecf3978627e4ba8bad5b971ca47e7e3181f152c2` |
| Source inventory SHA-256 | `70e90592450c8eea3af04418c83c330b100f836e7034acb3b7c50de28ee6a0a0` |
| Manifest SHA-256 | `6b13cd15dcfede48a8c015a56ad5e291e68155ec0b35901882c13b246fe7e032` |
| Distribution files | 146 |
| ZIP size | 11,608,731 bytes |
| ZIP SHA-256 | `e4e347ff4dceeda1b8d580f425bfa2ff58f7abbd3d30b34596823d40deca8bbe` |

The catalog remains 148 feasible language/platform pairs across 23 targets.
Two fixtures at each of O0/O1 produce 592 cells per compiler host.

| Matrix host | Compiled | Native-byte matches | Checked target executions | Explicitly unexecuted |
| --- | ---: | ---: | ---: | ---: |
| Native reference | 592 | Reference | 408 | 184 |
| Node | 592 | 592 | 408 | 184 |

Both matrices record zero failures. Every advertised i51 fixture requires
actual target execution. The separate native/Wasm i51 assembly gate passes all
75 comparisons. The 184 unexecuted cells retain their explicit runner or
platform limitations; compilation does not become an execution claim.

The [matrix evidence index](audit/2026-12-01/wasm-recovery/current-wasm/index.json)
binds the source, package, runner and report identities. Its
[raw qualification archive](audit/2026-12-01/wasm-recovery/current-wasm/qualification-artifacts.tar.xz)
retains 5,601 files in 5,032,408 bytes, SHA-256
`79f35f17f35f37d0511dfc339597493c40423c351e6f74bff90b4c302942fce0`.

The [fresh native manifest](audit/2026-12-01/wasm-recovery/current-native/manifest.json)
binds a complete native installation from the canonical builder to unchanged
source, installed-file and runner inventories:

| Focused native gate | Passed |
| --- | ---: |
| Interrupt-stack controls across all five i51 platforms | 40/40 |
| Pascal output, buffer and minimum-integer cases | 18/18 |
| Small-board language/runtime controls | 104/104 |
| Example programs across five platform harnesses | 15/15 |

Expected-error controls are included in their respective control totals.
The [native artifact bundle](audit/2026-12-01/wasm-recovery/current-native/artifacts.zip)
is 859,216 bytes, SHA-256
`7197bb070267ef5e8cb9321a6b27962cc60f1bd3b8cb169e8fded7f353622cdd`.
These native results and the hosted comparisons have separate receipts.

## Reconciled concurrent work

Main `ce51d6d67f7ae8f6577af817225016843c495955` merges PR #92 and changes only
`doc/I51-PLAN.md` and `mach/i51/README`. The reviewed ABI documentation is
retained with seven corrections: the repaired 32-byte small-board ISR reserve;
real hardware-stack contents; ordinary-return versus nonlocal HSP restoration;
public argument/result ABI versus optional frames; em22/i51 floating-size
differences; non-nesting and bounded interrupt stacks; and the actual STC12-only
SDCC sweep alongside five-platform suite/example invocations.

PR #63 advanced from its previously preserved `445e667d` head through
`573334e426b37c4f8777601ffe4343b0d56614d6`. Its new five-platform emulator wiring
uses the same runner/model mappings already present in the canonical matrix.
The current matrix additionally retains the emulator process status while
checking the complete UART result and guest status byte. Its later builder
repair targets an older independent i51 builder and stdout-assignment backend;
the frozen candidate already uses the canonical builder adapter and an explicit
assembly output buffer.

Merge `6b71dda81ffa1e874c2ee5c517fd49325d44ce0c` therefore preserves this updated
PR #63 ancestry with no file changes. Its tree and its first parent's tree are
both `150b0d4516e51a80969573a25cd35843445a5b0c`. The
[reconciliation record](audit/2026-12-01/wasm-recovery/closeout-reconciliation.json)
records the inspected heads, retained implementation and source boundary.

## MIPS package reproducibility finding

The [MIPS investigation](audit/2026-12-01/wasm-recovery/mips-repro/README.md)
explains a changed assembler WebAssembly module between the old and fresh
packages. The unchanged `mach/mips/as/mktables.lua` emits token declarations
using Lua `pairs(words)` order. Reordering only those 221 declarations to the
order recovered from the old module reproduces all nine old embedded parser
arrays exactly. The remaining instruction differences correspond to token
constants, parser bounds/sentinels and relocated data addresses.

This is a retained, pre-existing reproducibility issue. No generator repair
is included in the frozen source, and the old and new distributions are not
claimed to be byte-identical. Sorting one shared keyword list for both emission
loops remains a separate follow-up. The
[compact evidence archive](audit/2026-12-01/wasm-recovery/mips-repro/evidence.zip)
is 22,203 bytes, SHA-256
`d2d6a98353d6cc214860bfdf64846ee8c0530eae856167621b7ac7fd6f1e9f15`.

## Delivery status

- [x] Recover and independently audit the original complete package and receipts.
- [x] Integrate PR #91 while retaining the reproduced interrupt-reserve repair.
- [x] Rebuild the frozen source and pass the native/Node matrices, i51 assembly
  comparisons and focused native controls.
- [x] Reconcile concurrent documentation and superseded PR #63 work without
  changing the measured compiler/runtime/build inputs.
- [ ] Complete the final candidate's applicable remote CI and browser/editor,
  embedding, CP/M and offline gates; audit the downloaded artifact.
- [ ] Integrate with an expected-head check, verify the resulting main CI, and
  align the existing `default` branch.

Physical boards, mobile/webviews and full language conformance remain outside
these bounded fixture and emulator results.
