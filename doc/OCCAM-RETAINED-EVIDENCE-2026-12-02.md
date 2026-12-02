# Retained Occam runtime evidence — 2 December 2026

## Problem and scope

The Python Occam runtime gate checked compiler diagnostics, runtime diagnostics
and binary file output during execution, but its final receipt discarded some
of those observations. Rechecking an old receipt could confirm its expected
diagnostic label without seeing the actual stderr. The file test deleted its
four output bytes after checking them. Successful compiler commands, exit
codes and stdout were also absent from the per-case evidence.

This follow-up changes `scripts/test-occam-runtime.py` and adds an independent
receipt verifier and corruption controls. It does not change the compiler,
target runtime, 8051 work or the separately implemented JavaScript Occam host
harness. Earlier receipts retain their original evidence limitations.

## Recorded observations

Each new receipt has `retained_evidence_version: 1`. Existing case names,
optimization values, kinds and fields remain available. Additional fields
retain the actual compiler command, exit code and both output streams as
hexadecimal bytes; runtime rows retain their command and actual stderr as
well as the existing stdout and exit code. Copied input sources and explicit
output-relative executable paths make each row independently locatable.
Top-level original compiler, emulator, source-root and output-root paths bind
every observed command to its declared source and output. Replay compares
these original absolute strings without requiring those original locations
to exist, so the retained bundle can be moved safely.

The file test preserves distinct `files-O0.roundtrip.bin` and
`files-O1.roundtrip.bin` files, their lengths and SHA-256 hashes. It removes
stale file outputs before running. A new invocation removes the previous
`qualification.json`, and writes a replacement only after its complete
observations pass the verifier.

ALT blocking/nonblocking observations deliberately share one compiler call
per optimization. A 44-row full-EM receipt contains 44 compiler observations,
42 compiler invocations, 30 target executions and 14 compiler rejections.
Those observations are not 44 distinct compilations or executed programs.

## Independent checks

`scripts/occam_runtime_evidence.py` has explicit fixture membership and
expected outputs, diagnostics and exit conditions. It requires the complete
set at both optimization settings, verifies source/executable/log bytes, and
binds target, optimization and source/output names in observed commands.
ABI controls retain their exact preprocessor flag. With `--source-root`, it
also compares copied inputs and the source inventory against the caller's
reviewed checkout.

The file oracle checks the literal bytes `00 ff 41 0a`; updating a hash to
match incorrect data cannot satisfy it. Rejection cases require actual stderr
containing the independently expected diagnostic and an appropriate exit
status. Merely changing the expected-diagnostic label does not qualify a row.
The runtime gate invokes this verifier before publishing its receipt.

`tests/occam/retained-evidence.py` takes a real completed receipt and corrupts
temporary copies. Its 13 control groups cover missing/changed diagnostics,
compiler streams and statuses, incorrect command flags/source/output, bad
positive output, missing/changed/rehashed file bytes, source/executable
corruption, same-basename path substitutions, swapped runners,
omitted/duplicate/relabelled cases and paths outside the bundle.
Legacy receipts cannot be silently promoted to the stronger evidence format.

## Reproduction and qualification boundary

The initial local pilot used the verified native compiler package built from
`8ae423cd8371c491ec2c30a438981b75627638c7`, with tree
`85575a2e7007e6f088d93a0b6088f4af0f31c65c`. Its Linux artifact is
[15550038385](https://github.com/CrispStrobe/ack/actions/artifacts/15550038385),
outer ZIP SHA-256
`b2ee923b6ffae2078eabae18d47ffcd902f9514f811dd54b1a88b1c0835637d5`.
The package tar SHA-256 is
`92ab0940f55768c2a51c8e29a91f97318b6c788d276f7714d32e0201c0f9537d`.
The compiler package was retained unchanged; it was not rebuilt from the new
harness source. Exact tested harness revision and dirty state are recorded
in each newly emitted receipt.

Run the following from the reviewed checkout, with `STAGING` set to a native
ACK installation containing the checked EM interpreter:

```sh
python3 scripts/test-occam-runtime.py --staging "$STAGING" --target em22 --output .obj/occam-evidence/em22
python3 scripts/occam_runtime_evidence.py --output .obj/occam-evidence/em22 --source-root .
python3 tests/occam/retained-evidence.py --output .obj/occam-evidence/em22
```

Repeat with `em24` and `em44` in both target and output arguments for their
separate data models. The initial local pilot passed 44 controls per model,
including 30 target executions and two retained file artifacts, followed by
standalone replay and the then-current 12 corruption-control groups on each model.
Independent review subsequently exposed same-basename command-path
substitutions; the original-location binding and thirteenth group repair that
internal-consistency gap. They do not authenticate arbitrary rewritten receipts.
Final remote-source qualification and applicable CI remain separate gates.

The original clean `8ae423cd` Python gate also passed its 44 EM22 controls;
its receipt is rejected by the new replay because it does not contain the
new retained-evidence contract. That distinguishes the evidence repair from
a compiler or target-behavior change.

The verifier audits retained observations; it cannot prove that fabricated
observations represent a process that actually ran. Source revision, compiler
package provenance and the CI execution record remain necessary. Terminal
mode and descriptor checks are still recorded as booleans. This work does
not upgrade earlier JavaScript-host receipts, establish new target support,
or claim fresh Linux/QEMU, browser, mobile or physical-device execution.
