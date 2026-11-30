# IEEE constants and signed-zero continuation

Status: implementation in progress; no new qualification claimed yet.

## Starting point and scope

This phase starts at `1ec999d960edf6dcc4bb1a270c6585575eef1f04`, the
reviewed numerical/host repair merge. The eight post-merge push workflows
(four on each of `main` and `default`) completed successfully. No open PR
was present when this continuation began.

The next A4 substep covers explicit IEEE infinity, quiet NaN, and signed
zero through shared constant arithmetic, C constant folding/conversions,
and EM emission. Primary execution cells are ANSI C on `linux386` and
`linux68k`, at default optimization and `-O6`. Native qualification must
also exercise Linux 32-/64-bit processes, macOS, and Windows LLP64.

The intended oracles are exact static-data bit patterns, independently
computed decimal rounding, native IEEE arithmetic with explicit NaN and
zero-sign checks, and execution of target fixtures. Malformed interchange
and unsupported-format controls must remain explicit failures.

## Design decisions

- Keep the existing `flt_arith` layout and finite precision. Reserve a
  dedicated exponent encoding for specials, with explicit classifiers and
  constructors. A finite sentinel must never stand for a quiet NaN.
- Preserve nearest-rounding zero signs through arithmetic, underflow,
  conversions, and serialization. Exact cancellation produces positive
  zero; multiplication/division use the operand-sign XOR.
- Make unordered comparison a distinct result. C comparisons with NaN
  must follow their operator's unordered rule instead of treating that
  result as an ordering.
- Provide reserved float-typed C constants for the `NAN` and `INFINITY`
  macros, and diagnose their use with unsupported floating formats.
- Carry canonical `inf`/`nan` spellings through compact/readable EM and
  encode IEEE binary32/binary64 bytes explicitly. Legacy formats must
  diagnose unsupported special values rather than emit an arbitrary
  finite number or reserved operand.
- Preserve history and push incremental checkpoints on
  `codex/ieee-constants-20261130`. Integrate only after relevant gates pass.

This phase does not extend the scanner's numeric-token limit, implement
dynamic rounding modes or signaling-NaN payload semantics, qualify new
hardware, promote a DOS/CP/M consumer pin, or publish a release.

## Validation record

Results, regression receipts, exact qualified revisions, and remaining
limits will be appended as implementation and qualification finish.
