# Exact wide-value regression scope

Run the installed native compiler on the existing **32-bit** `linux386` and
`linux68k` targets. This gate exercises their 64-bit C `long long` values; it
does not add or qualify a 64-bit target ABI.

```sh
python3 scripts/test-wide-integers.py \
  --staging /absolute/compiler/staging \
  --compiler-source /absolute/compiler/source \
  --target linux386 --target linux68k \
  --output /absolute/fresh/evidence
```

The named QEMU user-mode runners must be available on `PATH`. Missing tools,
compilation failures, signals, timeouts, wrong output and nonzero guest status
are failed cells. The script continues after individual failures and writes a
JSON report after every cell. Each evidence directory contains its actual
generated/copied inputs, exact expected output, command logs and executable.
It also records the harness/compiler source identities, staged-file inventory,
runner hashes and artifact hashes. `--compiler-source` records the supplied
checkout; the caller must retain the build evidence that binds it to staging.

The default requires all 14 fixtures at `-O0`, `-O1` and `-O6`. Two targets
therefore make 84 cells. Explicit fixture/optimization selection narrows the
recorded scope. The eight inherited `tests/plat/long-long` fixtures retain
their existing `test.c`/`test.h` oracle and EM startup convention (`-.e` at
linking), requiring exactly `@@FINISHED\n` without failure messages.

The other six fixtures cover literal spellings and exact static values,
constant/runtime arithmetic, unsigned constant/variable shifts, large unsigned
and signed divisors, narrow/wide conversions, separate-unit calls with live
caller values, and `printf`/`scanf`. Python arbitrary-precision arithmetic
computes the expected values. The target observer reads bytes through unsigned
characters, so target 64-bit formatting, shifting, comparisons and repeated
target-side expected constants do not implement that oracle. The separate
formatted-I/O fixture checks those interfaces explicitly. A real compiled
control must match its correct expectation and reject a deliberately changed
expected value.

New cases use defined arithmetic: unsigned overflow is reduced modulo 2^64,
shift counts stay in 0..63, signed quotients truncate toward zero, and
`INT64_MIN / -1` (including remainder) is excluded. Historical inherited
fixtures keep their original dialect assumptions. No language-wide conformance
or coverage of every 64-bit operand is inferred from this bounded gate.
