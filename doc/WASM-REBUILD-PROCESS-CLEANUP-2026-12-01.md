# EM rebuild process cleanup — 2026-12-01

**Current status, 2 December 2026:** predecessor `8ae423cd` passes its 23
process controls, 67-step WASM workflow, actual 2,460-member/34-archive
regeneration, independent package audits and all ten applicable CI jobs,
including macOS. #108 now incorporates merged #107 compiler/runtime changes
at `2c48ceb8`; that newer source requires fresh applicable qualification and
artifact verification before integration/main/default delivery. [The delivery
record](WASM-DELIVERY-2026-12-02.md) preserves both source boundaries. The
original regression and stacked-branch history below remain unchanged.

[PR #108](https://github.com/CrispStrobe/ack/pull/108) repairs process cleanup
in `scripts/test-em-library-rebuild.py`. It follows the complete-member
regeneration gate in [PR #105](https://github.com/CrispStrobe/ack/pull/105),
whose existing hosted qualification is preserved while this repair is saved
and checked on a separate branch.

## Reproduced defect

The command helper starts each build command in its own session/process group.
On timeout, the original helper sent `SIGTERM` to that group and waited for
the immediate command leader. It sent `SIGKILL` only if the leader remained
alive after five seconds. A leader that exited promptly could therefore leave
a descendant that ignored `SIGTERM` running after the helper returned. A
leader killed by a signal before timeout also left such descendants untouched.

Surviving work could still modify the log and generated files while the gate
hashed its log or retained a failed rebuild's outputs. The original process
exit status alone did not establish a stable failure-capture boundary.

The independent reproducer confirms both cases. A real descendant announces
readiness, ignores `SIGTERM`, and waits for a FIFO command. Only after the
helper returns does the test tell it to write. With the original helper, both
the timeout and killed-leader cases accept that command and change the output.
This establishes post-return work directly, without a delayed-write timing
assumption.

## Repair

The helper now sends final `SIGKILL` to the process group after every timeout,
including when its leader has already exited. It performs the same cleanup
after a signal-terminated leader. An already-disappeared group is accepted by
handling `ProcessLookupError`.

The helper retains the actual leader exit status and the independent timeout
flag. In particular, a graceful exit of zero after `SIGTERM` still records
`exitCode: 0` and `timedOut: true`; it is not misclassified as a completed build.
Ordinary successful commands and nonsignal failures preserve their output and
exit codes. Existing source, archive, recipe, deletion-scope and protected-input
checks are unchanged.

Cleanup directly covers the command's process group. A process deliberately
creating another group or session is outside that direct signal. No compiler,
target runtime, 8051 assembler or Pascal implementation is changed by this PR.

## Qualification and exact source

The implementation checkpoint is
`14c826afcedd9c3f2e03a4991dfac2f122bb9c67`, Git tree
`63f4e7c756849a2f6cfda85da6bd8789d1850f36`, based on #105's
`0eeb578394a316568ac47bc220f9539fe01fa67c`.

| Gate | Result |
| --- | --- |
| Original helper with all 23 current control groups | 21 pass; exactly the timeout-survivor and killed-leader-survivor groups fail |
| Repaired helper with identical controls | 23/23 pass |
| Independent rerun from clean, published `14c826af` | 23/23 pass; exit zero |
| Normal success and ordinary exit `7` | Exact status and output preserved |
| Graceful exit zero after timeout | Timeout retained; disappeared group accepted |
| Fixture cleanup after passing and deliberately failing controls | No live fixture processes remained |

These are Linux/Python process and harness controls. The 19 pre-existing groups
continue checking independent archive bytes and padding, exact selected output
scope, recipe counts, retained staging and protected inputs. Four new groups
exercise actual process behavior. Tests clean up their own groups even when
running against the deliberately failing original implementation.

The [evidence summary](audit/2026-12-01/em-rebuild-process-cleanup/summary.json),
[clean-source receipt](audit/2026-12-01/em-rebuild-process-cleanup/clean-source-controls.json)
and [raw evidence bundle](audit/2026-12-01/em-rebuild-process-cleanup/controls.tar.xz)
preserve the source snapshots, identical test input, original failures, passing
logs, identities and environment. The initial socket-based fixture could not
run in this environment and is recorded separately as unavailable. The completed
regression uses filesystem FIFOs and needs no socket permission.

Reproduce the current controls from the repository root:

```sh
python3 -B tests/wasm/em-library-rebuild.py
```

This does not explain the previously observed Ninja preflight `SIGKILL`s and
does not substitute for actual regeneration of all 2,444 library members and
34 archives. The [EM library report](WASM-EM-LIBRARIES-2026-12-01.md) retains
those separate source and qualification boundaries. No new native/WASM package,
cross-host result or browser result is claimed by this local control run.

## Delivery order

Recent branches and PRs were reconciled before this change. #100 is already
included in #93, and #105 is based on the current #93/main reconciliation.
The separate 8051 owner has #95 and #107. Neither is replayed or modified here.

Keep the #105 run on `140a162e` intact. Its closing `0eeb5783` changes only
documentation and evidence; the recorded content comparison preserves that
distinction. This follow-up changes the rebuild harness and therefore needs
its own applicable CI, including the actual regeneration gate.

Integrate qualified #93 first, retarget and qualify #105 on main, then retarget
this follow-up to main. Inspect intervening changes and the actual prospective
tree before each integration. Do not merge either stacked PR into its work
branch. Final main/default alignment remains conditional on all applicable
integrated-source checks and artifact audits.
