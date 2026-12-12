# Compiler diagnostics and host portability

HP-1 through HP-5 are complete. [Delivery history](../HISTORY.md#2026-12-12--inlining-c-diagnostics-and-loop-arithmetic)
records the revisions, commands and original failures. See the
[initialization review](HOST-INITIALIZATION-REVIEW.md) and
[compiler checks](HOST-DIAGNOSTICS.md). Follow the
[ACK execution rules](../PLAN.md#execution-rules) for the remaining work.

## P1 host widths

The first [loop arithmetic regressions](EGO-WORD-RECURRENCES.md) cover
16- and 32-bit EM words on a Linux x86-64 compiler host. The additional
hosts and field-level checks below are still required.

- [ ] **HP-6. Audit host widths.** Measure `long`, pointers and label signedness
      on LP64 Linux/macOS, LLP64 Windows x64 and wasm32. Exercise boundary
      constants, shifts and serialized offsets. For a fixed target, require
      the expected values and field bytes or an explicit range error. Keep
      [target layouts](TARGET-DATA-MODELS.md) and [EM44W](WIDE-MODEL-TASKS.md)
      under their existing contracts.

## P2 reproducibility

### HP-7. Compare emitted code across compiler hosts

The [Linux and Wasm sample](../HISTORY.md#linux-and-wasm-sample-for-hp-7)
records the first four linked image comparisons and their hashes.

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
are byte-identical to [ACK's original notice at 2e36ef84](https://github.com/CrispStrobe/ack/blob/2e36ef84d607c80a5312b22352789178396e3f30/Copyright).
The [current distribution notice](../Copyright) also credits Trapier.
All eleven touched files point to that notice. The [fork README](https://github.com/Godzil/ack/blob/0f10f91839aa42dfc97bbc92a4178601f4a5dffe/README)
credits Trapier and describes the BSD-style terms.

These terms allow selective adaptation without a clean-room procedure.
The adapted code credits the originating commits. Retain the applicable
notices, including © 2013 Manoel Trapier, the conditions and disclaimer in
source. Reproduce them in binary distribution materials. Do not use the
university's, authors' or contributors' names for endorsement without prior
written permission. This review covers the two linked changes only.
