# MINIX pilot candidate and concurrent-work review

Status: local qualification and portable evidence replay passed; applicable
remote CI, artifact audit and delivery remain open in
[PR #127](https://github.com/CrispStrobe/ack/pull/127).

## Candidate identity

The [candidate receipt](candidate-review.json) compares all 8,006 implementation
entries, including Git modes and object identities, between locally qualified
source `de76f10ef2007a730adfa2a76f29a15b26ddd6ae` and evidence candidate
`8855f2c37c7ebdcfe71f7da095de0896ea28f6fd`. Every entry matches. The exclusions
are explicitly limited to `PLAN.md`, `README.md` and `doc/`; the added independent
audit/replay programs are retained under `doc/` and are not part of the production
runner or its build/qualification harness. Later documentation-only closeout
does not relabel the earlier source or execution observations.

The [local evidence](../README.md) retains the four C cells, 29 controls, two
process-cleanup observations, distinct authenticated compiler and freshly built
runner provenance, independent audit, auditor rejection controls, and a complete
portable replay. This candidate identity check does not repeat those executions.

## Remote gate observations

The [initial CI snapshot](initial-ci-pending/snapshot.json), last confirmed at
07:15:56 CET on 3 December 2026, preserves the original queued state for both
PR #127 and PR #128. Raw normalized tool results and the exact request/source
mapping are retained alongside it. Older cancelled runs and policy-skipped
native hosts retain their actual status.

The [subsequent observation](ci-started.json) records that source `de76f10e`'s
Linux, numerical and one consumer job have started. The WASM and second consumer
job were still queued at that observation. No successful outcome is inferred
from an active job. Required source workflows are:

| Scope | Run |
| --- | --- |
| Linux/native, including the fresh compiler and pilot | [47047189226](https://github.com/CrispStrobe/ack/actions/runs/47047189226) |
| Full hosted WASM matrix | [47047189202](https://github.com/CrispStrobe/ack/actions/runs/47047189202) |
| Numerical runtime | [47047189219](https://github.com/CrispStrobe/ack/actions/runs/47047189219) |
| Both consumer jobs | [47047189404](https://github.com/CrispStrobe/ack/actions/runs/47047189404) |

The new native artifact must be downloaded and independently audited when
available. Its fresh compiler source remains distinct from the earlier
`51c3e61b` compiler used in the local pilot. Branch refs must be read again before
any guarded merge or non-forced `default` alignment.

## Concurrent DOS386 stack-pointer fix

[PR #128](https://github.com/CrispStrobe/ack/pull/128) appeared during this
continuation at source `632f934dba00c7dd3e16f9d62a7ec72fc36922a6`, based on
delivered main `ea20570b4f8c89230c24812a943c06126b7b3759`. It changes the DOS386
loader stub and a package regression; it does not duplicate the MINIX runner.
It is not included in this pilot candidate.

The [independent review](pr128/review.json) found no implementation blocker.
The loader uses a full-width `MOV ESP` before the first push on the selected
32-bit stack, clearing the stale upper half while preserving the previous
save/restore and interrupt ordering. [Fresh reassembly](pr128/reassembly.json)
with the authenticated retained native tools reproduced the original 804-byte
stub exactly and produced an 808-byte patched stub with the intended encoding.
The original source, intermediate objects, linked outputs, final stub bytes and
command logs are retained under `pr128/`.

That small source/reassembly review is not an execution qualification. The
PR body's separate Brickwright/FreeDOS and DOSBox observations remain author
claims until their raw evidence is available for independent review. This
change alters DOS386 executable prefixes and compiler filesystem payloads;
the unchanged-package result from PR #126 cannot be reused for it. It needs
fresh source-bound native/hosted comparisons, strict DOS executions, package
auditing and its applicable CI before integration.

This checkpoint makes the concurrent work explicit without replaying either
branch, broadening the four-cell pilot, or promoting queued tests to passes.
