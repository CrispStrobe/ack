# Embedding fixture failure and narrow repair

These records preserve two failures against clean compiler source
`0a96a620e672061d4626ae38399950951fcfcb1d` and the same immutable 146-file
package. Its manifest SHA-256 is
`d30979cb45a9b59d199f24458efe472f614cb1b88b8002a224536eaeb89105ca`.
The [index](index.json) records compressed and decoded hashes. The original
qualification receipts remain failed.

## Observed failures

- Firefox completed five native-identical language downloads, then timed out
  selecting Occam. The standalone `tests/wasm/embedding.html` selector offered
  only C, Pascal, Modula-2, BASIC and Fortran; its companion module also lacked
  the Occam name and example. The harness already required all six languages.
- WebKit initially stopped at a separate Playwright assertion default of
  five seconds while Fortran's `f2c` stage was running. The context/UI budget
  was already 30 seconds. There were no page errors.
- A diagnostic-only run against the unchanged harness, fixture and package
  applied that existing 30-second budget to assertions. Fortran completed and
  downloaded native-identical bytes; the run then reproduced the missing
  Occam option. The retained screenshot and DOM observation show the
  successful Fortran result and five available options. This diagnostic is
  not a passing embedding qualification.

## Repair and scope

The fixture adds the existing `tests/occam/hello.ocm` example, its filename,
selector option and display name. The maintained harness explicitly applies
its bounded `--timeout` value only to successful compilation and the deliberate
compiler-error completion assertion. Immediate UI state checks retain their
normal budget. Cancellation still must stop within five seconds; its oracle
and all byte, output, lifecycle and local-network checks are unchanged.

The separately discovered CP/M worker summary counted 63 controls despite
64 passing rows in each host's original report. Reporting is corrected by
deriving the count from validated rows and rejecting unequal host counts.
This changes no control result or required-control validation.

The syntax/scope receipt is a narrow static check. It does not substitute for
the repaired browser gates. Those gates need a newly identified clean source
and package; the earlier compiler matrices remain bound to their original
revision. No compiler stage, target runtime or packaged consumer asset is
changed by these fixture/report repairs.

## Reproduction

Check out the recorded source, build with Emscripten 4.0.23, and run the
maintained CP/M native/API prerequisite to obtain its `cases.json` and
`qualification.json`. Invoke `scripts/test-wasm-embedding.py` with that
package, those two prerequisite paths and `--browser firefox` or
`--browser webkit`. The exact diagnostic command and unchanged input hashes
are retained in `webkit-diagnostic-receipt.json`. Timing of the initial
WebKit five-second failure depends on host load; the missing Occam option is
deterministic. Decode any `.json.gz` with `gzip -dc` and verify the decoded
hash against `index.json`.
