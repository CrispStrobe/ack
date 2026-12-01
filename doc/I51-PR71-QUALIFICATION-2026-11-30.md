# i51 register-allocator integration qualification

The integrated source `f9ed21da889a6e3a850de7a903b6a607d25934b0` includes PR #71,
main through PR #70, the language-runtime repairs and the Fortran storage
change. A fresh native build of STC12, STC15, STC89, STC15W, generic MCS51,
EM22 and EMVM was used here; no old ACK compiler stage or target runtime was
copied into this staging. The emulator was rebuilt from the current wrapper
and pinned emu8051-stc `df59238d` source.

This matters because PR #71 changes generated code and moves the hardware
stack start to `0x50`, reserving `0x40..0x4f` for the callee-saved variable pool.
Older image-size and execution measurements remain historical. The retained
receipts identify the new compiler and runtime bytes rather than carrying
those measurements forward.

## Small-board language profiles

All **72/72** explicit C, Pascal, Modula-2 and BASIC integer-profile cells pass
on STC89 and STC15W: O0/O1, ordinary cases and deliberately wrong expectations.
The BASIC ON ERROR case is included. All **32/32** Fortran integer/array cells
also pass across STC12, STC15, STC89 and STC15W with the same positive/negative
and optimization controls.

The following are fresh positive image sizes; the O0/O1 sizes agree for these
fixtures. Every executed image remains subject to the target's flash limit
and runtime stack/memory guards.

| Fixture | STC89 bytes | STC15W bytes |
| --- | ---: | ---: |
| C arithmetic | 1,650 | 1,697 |
| C arrays | 1,190 | 1,237 |
| Pascal arithmetic | 5,768 | 5,815 |
| Pascal arrays | 6,001 | 6,048 |
| Modula-2 arithmetic | 3,337 | 3,384 |
| Modula-2 arrays | 3,861 | 3,908 |
| BASIC arithmetic | 4,290 | 4,337 |
| BASIC branches | 4,093 | 4,140 |
| BASIC ON ERROR | 3,974 | 4,021 |
| Fortran integer core | 4,546 | 4,593 |
| Fortran integer arrays | 3,641 | 3,688 |

Additional gates pass: two host and 48 target callback cases; nine diagnostic
configurations; eight Pascal string/boolean-write cases; the runtime clobber
table; generated boot files for all five i51 platforms; and debug/listing maps
on STC12 and STC89. Each debug probe executes all eight mapped source-line
addresses and confirms that `-Gline` adds no code. The seeded differential fuzz
run has 38 matching executions; two programs have no usable EM reference and
are explicitly not counted as matches.

## General console limits remain explicit

The STC89/STC15W flash limits remain 8,192/8,185 bytes. Xdata remains 256 bytes,
with the main EM stack top at 224, 32 bytes reserved for interrupts and a
48-byte minimum stack at reset. Neither hardware nor firmware limits were
changed to make a test pass.

| Existing console fixture | STC89 image | STC15W image | Observed result |
| --- | ---: | ---: | --- |
| Pascal hello | 6,337 | 6,384 | Exact success text and zero status |
| Pascal nested arithmetic | 7,991 | 8,038 | Fits flash; runtime guard emits `10 ed` |
| Previous compact Pascal arithmetic with console output | 7,038 | 7,085 | Fits flash; runtime guard emits `10 ed` |
| C `puts` hello | 11,243 | 11,290 | Rejected by the real flash limit |
| C formatted integers | 18,857 | 18,904 | Rejected by the real flash limit |
| Modula-2 `InOut` hello | 33,352 | 33,399 | Rejected by the real flash limit |
| Modula-2 formatted integers | 33,959 | 34,006 | Rejected by the real flash limit |
| BASIC `PRINT` hello | 34,819 | 34,866 | Rejected by the real flash limit |
| BASIC formatted integers | 35,886 | 35,933 | Rejected by the real flash limit |

Linked symbols show that Pascal hello ends static storage at 115, leaving 109
bytes below the main stack top. The nested and old compact console programs
end at 154 and 164, leaving 70 and 60 bytes respectively; they pass the reset
minimum but exhaust their runtime budget. All these probes were repeated at
O0/O1, and both failures and passes are retained. The advertised small-board
profile therefore remains the independently executed integer fixtures.

## Native test-suite scopes and CI

The unfiltered 58-case suites were first run with no capacity exceptions or
skips. This distinguishes actual execution from the exclusions. The final
measured CI configuration has:

| Platform | Executed and passed | Expected capacity rejections | Inapplicable allocation fixture skipped |
| --- | ---: | ---: | ---: |
| STC12 | 55 | 3 | 0 |
| STC15 | 56 | 2 | 0 |
| STC89 | 45 | 12 | 1 |
| STC15W | 45 | 12 | 1 |
| Generic MCS51 with 32 KiB external RAM | 58 | 0 | 0 |

STC12 excludes `bss`, `SemaTest` and `StringTest` for memory. STC15 excludes
`bss` and `SemaTest`. Each small STC excludes `bss`, `newdispose`, `pascalsets`,
`setjmp`, `structcopy`, `bug-164-faddrn`, `ConvTest`, `NestProc`, `OpenArray`,
`SemaTest`, `Set100` and `StringTest`; these have observed flash-limit or
runtime-memory rejection. The `calloc` fixture requires successful allocation,
whereas the allocator's minimum 512-byte break request cannot fit these
256-byte parts. Its original assertion failure is preserved before the scoped
skip is applied; it is not counted as an execution pass.

Both `bug-157-i80-varargs` and `bug-22-inn` now pass on the small STCs. CI removes
them from the old capacity exception lists so future regressions fail the gate.
The suite's optional `--output` mode retains each source hash, compile command,
compiler diagnostic, image hash/size, exact UART bytes and runner result.
An `always()` CI upload preserves these directories even if a gate fails.

The [audit index](audit/2026-11-30/i51-pr71/index.json) contains the original
unfiltered reports, final scoped reports, language and helper gates, console
capacity probes, linked static-memory symbols, build identity and stage hashes.
Harness commit `d6514f26c` and scope commit `404f02259` change no compiler or
runtime inputs from the freshly built `f9ed21da8` source. These are native
compiler and CPU-model results, not physical-device or hosted-WASM qualification.
