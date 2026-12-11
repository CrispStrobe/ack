# Compiler diagnostics and host portability

All seven items are open. Start HP-1 and HP-2 independently. Each can ship
without waiting for the wider host audit. Follow the [ACK execution rules](../PLAN.md#execution-rules)
and record merged results in [HISTORY.md](../HISTORY.md) with the revision,
host, target, command and before/after evidence.

## P0 fixes

The baseline is [ACK 2e36ef84](https://github.com/CrispStrobe/ack/commit/2e36ef84d607c80a5312b22352789178396e3f30).
The C probes used the checksum-verified Linux x86-64 package from
[run 48859783049](https://github.com/CrispStrobe/ack/actions/runs/48859783049).
The inliner diagnostics came from compiling its source with GCC 14.2.

### HP-1. Initialize the EGO return label

In [substitute](../util/ego/il/il3_subst.c), a callee that falls through
needs no branch label. That path passes an uninitialized `lab` to `modify`
and potentially to `mod_actuals`. [The dereference](../util/ego/il/il3_change.c)
is conditional. No incorrect guest result has been demonstrated.

- [ ] Initialize `lab` to `NULL` and retain label creation for early returns.
      Compile the translation unit with the build's generated headers and
      defines. GCC diagnoses the original at line 102 with each of the two
      flag sets below. Both passed on a local one-line trial.

  ```text
  -O2 -Werror=maybe-uninitialized
  -O0 -fanalyzer -Werror=analyzer-use-of-uninitialized-value
  ```

- [ ] Extend the [driver tests](../scripts/test-driver-optimization.py) with
      fall-through, multiple-return and nested calls. Use a native ACK host
      with EGO and libconfig. Compare EM44 executables from `-O0` and
      `-O4 -Q` in `em_int`. ACK [selects the inliner at level 4](../util/ego/em_ego/em_ego.c).

**Done when** both GCC checks pass, each optimized case reports a positive
[`inline substitutions` count](../util/ego/il/il.c) and the intended call
disappears from the optimized EM. Require the expected output and exit status
at both levels and identical image bytes on a repeat build at the same level.

### HP-2. Support `#warning` in the C preprocessor

For each of `em44`, `eater65c02`, `linux386` and `cpm`, run
`ack -m<target> -ansi -c probe.c` in a fresh directory. Prepend each input
below to `int main(void) { return 42; }`. Check the preprocessor diagnostic
separately from any driver output.

| Input | Observed on all four targets | Required result |
| --- | --- | --- |
| No directive | Object produced | Still succeeds |
| `#warning board default chosen` | Exit 1, unknown control | One warning with file, line and message, exit 0 and an object |
| Same warning between `#if 0` and `#endif` | Object plus an unknown-control warning | Object and no warning |
| `#error board missing` | Exit 1, no object | Still fails with the message and no object |

- [ ] Register the directive in [macro.str](../lang/cem/cpp.ansi/macro.str)
      and [init.c](../lang/cem/cpp.ansi/init.c). Handle both active input and
      `skip_block` in [domacro.c](../lang/cem/cpp.ansi/domacro.c). Use the
      existing warning reporter. Keep preprocessing in `cpp.ansi`.
- [ ] Add [preprocessor tests](../lang/cem/cpp.ansi/build.py) for the table,
      nested inactive branches, an included header and the line number of a
      following error. Keep genuinely unknown directives as errors.

**Done when** the standalone tests and four driver cases per target pass
and one supported Wasm C route gives the same message, severity and status.
Record the Wasm package revision separately from the native results.

## P1 diagnostics and host widths

- [ ] **HP-3. Review seven remaining files** from the initialization patch.
      Inspect `lang/cem/cemcom.ansi/{error,type}.c`, `util/arch/archiver.c`,
      `util/ego/ic/{ic,ic_aux}.c`, `util/ego/sr/sr_reduce.c` and
      `util/ego/ud/ud_const.c`. Trace each switch and non-returning error
      handler. For each finding, show why it is unreachable or already fixed,
      or supply a failing test and a verified fix.
- [ ] **HP-4. Catch new GCC and Clang warnings.** Inventory uninitialized-value
      warnings in EGO IL and `cpp.ansi` with compiler versions and flags. Add
      a CI check that rejects a deliberate regression and passes the corrected
      code. Promote only reviewed warning classes in the selected components.
- [ ] **HP-5. Run focused static analysis.** Add an on-demand GCC `-fanalyzer`
      job for the inliner, preprocessor and confirmed HP-3 paths. Reuse the
      build definitions. Show it detects the HP-1 baseline and passes the fix.
      Save diagnostics by file and revision and explain each exception.
- [ ] **HP-6. Audit host widths.** Measure `long`, pointers and label signedness
      on LP64 Linux/macOS, LLP64 Windows x64 and wasm32. Exercise boundary
      constants, shifts and serialized offsets. For a fixed target, require
      the expected values and field bytes or an explicit range error. Keep
      [target layouts](TARGET-DATA-MODELS.md) and [EM44W](WIDE-MODEL-TASKS.md)
      under their existing contracts.

## P2 reproducibility

### HP-7. Compare emitted code across compiler hosts

- [ ] After HP-6, use one revision, identical source paths, target libraries
      and flags. Start with C on EM44 and CP/M at `-O0` and `-O1` across
      the supported native and [Wasm](WASM.md) hosts. Reuse the
      [archive reproducibility checks](../scripts/test-em-library-reproducibility.py).
- [ ] Build twice per host. Compare EM first, then the linked target image.
      Save original hashes, identify the first differing stage and report
      unsupported combinations separately.

**Done when** each claimed combination has matching program output and exit
status on the same runner, plus matching bytes after any explicitly documented
metadata normalization. A changed instruction, relocation or data byte fails
the comparison. Report missing hosts as untested.

## Source and license

Manoel Trapier (Godzil) identified the [EGO initialization issue](https://github.com/Godzil/ack/commit/0f10f91839aa42dfc97bbc92a4178601f4a5dffe)
and added [standalone preprocessor support](https://github.com/Godzil/ack/commit/b31c94cf32c0c859a36198fd7c745c80c6cc2f15)
in 2013. The [optimizer license](https://github.com/Godzil/ack/blob/0f10f91839aa42dfc97bbc92a4178601f4a5dffe/LICENSE)
and [preprocessor license](https://github.com/Godzil/ack/blob/b31c94cf32c0c859a36198fd7c745c80c6cc2f15/LICENSE)
are byte-identical to [ACK's Copyright](../Copyright) at the baseline above.
All eleven touched files point to that notice. The [fork README](https://github.com/Godzil/ack/blob/0f10f91839aa42dfc97bbc92a4178601f4a5dffe/README)
credits Trapier and describes the BSD-style terms.

These terms allow selective adaptation without a clean-room procedure.
For adapted code, credit the originating commit and retain the applicable
notices, including © 2013 Manoel Trapier, the conditions and disclaimer in
source. Reproduce them in binary distribution materials. Do not use the
university's, authors' or contributors' names for endorsement without prior
written permission. This review covers the two linked changes only.
