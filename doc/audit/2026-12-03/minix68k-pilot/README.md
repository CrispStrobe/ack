# MINIX68K pilot retained-evidence audit

`audit-pilot.py` independently checks the retained native pilot using only
Python's standard library and read-only access to pinned Git objects. It never
imports the runner, the production harness, or either success predicate, and
never executes a guest or rebuilds a compiler.

```sh
python3 doc/audit/2026-12-03/minix68k-pilot/audit-pilot.py \
  --repo . --revision FULL_RUNNER_AND_HARNESS_REVISION \
  --evidence-dir /path/to/retained-wrapper-output \
  --output /path/to/new-audit-result.json
```

The input is the complete output from `scripts/check-minix68k-pilot.py`,
including `summary.json`, unchanged source snapshots, command logs, runner
binary and build receipts, `compiler-staging.tar.gz`, compiler receipt, and
the complete `pilot/` subtree. Evidence may be relocated: recorded original
absolute command paths are checked consistently but are not executed or
followed. Existing audit result files are never overwritten.

The auditor independently derives both canonical C inputs from pinned Git,
including the documented unsigned-short adaptation, and keeps their output
oracles literal. It requires the exact four fixture/optimization cells and
all 29 named controls. It reconstructs the independent hand-encoded images
and their deliberate corruptions, compares all copied executable bytes,
checks the exact recorded compiler/runner commands, and reads actual stdout,
stderr and guest-result files. Command exits, guest exits, rejection codes,
instruction/output budgets, loader fields and unnormalized output bytes must
agree. Missing, truncated, contradictory or changed required evidence fails.

The complete clean runner/harness source inventory is checked against Git,
as is the separately identified compiler source. Every retained native
compiler staging member and permission mode must match its original receipt.
The runner binary, generated build inputs, and copied build receipts are
rehashed. The result enumerates every original evidence file the audit read,
preserving command payloads and file identities for later replay.

This verifies retained observations, not a new execution. It covers four
native C cells plus 29 controls, not the complete 28-cell MINIX matrix, an
operating system, browser execution, or hardware. Host build-tool identities
and raw version output are retained claims; their external binaries are not
included or rebuilt. The native staging archive is separately identified and
does not recreate the original package or Actions ZIP. Auditor source can be
committed after qualification: its own digest is recorded separately from the
runner/harness revision passed through `--revision`.

## Observed local qualification

The first independent audit of runner/harness source
`de76f10ef2007a730adfa2a76f29a15b26ddd6ae` passed. Its 9,632-entry clean
source inventory was independently reconstructed from pinned Git, as was
the distinct 9,530-entry compiler source at
`51c3e61b190763f50ec0fa6d0576d6bb7a2954ef`. All 770 retained compiler staging
files and modes matched their receipt. All four canonical native C cells,
29 controls and 33 corresponding raw execution observations passed the
independent checks. The two process-cleanup controls retain their separate
historical-leak and fixed-termination observations.

`check-auditor-controls.py` uses temporary in-memory reader substitutions,
without modifying source or original evidence. Its final seven cases passed:
the complete evidence was accepted, and six altered inputs were rejected.
They cover a nonzero host/guest exit, a nonzero guest exit despite host exit
zero, wrong stdout with repaired hashes, missing raw stderr, a source
inventory tamper with repaired digest, and an omitted control with repaired
report hashes. These are auditor rejection controls, not additional guest
executions. Earlier passing controls are retained separately; the final suite
adds the explicit host-zero/guest-nonzero case.

## Complete portable replay

The [retention manifest](local-de76f10e/retention.json) identifies five parts of
a complete 19,586,256-byte local evidence archive. It contains all 375 original
files, 39,587,380 raw bytes and permission modes, including the native compiler
staging archive and actual runner. The [fresh replay](portable-replay.json)
verifies every part/member and passes the independent audit after extraction.
Run the command from the [historical replay worktree](../../README.md):

```sh
python3 doc/audit/2026-12-03/minix68k-pilot/replay-retained.py \
  --repo . --revision de76f10ef2007a730adfa2a76f29a15b26ddd6ae \
  --retention-dir doc/audit/2026-12-03/minix68k-pilot/local-de76f10e \
  --output /tmp/ack-minix68k-replay
```

The output must be new. No original workspace path, installed compiler, native
runner execution or running browser is required. The checkout must contain the
pinned source objects. [Original audit](audit-first.json),
[final auditor controls](auditor-controls-final.json), and
[relocated independent audit](portable-independent-audit.json) preserve their
individual identities. Earlier control receipts remain distinct from the final
seven-case suite. The [failed development trial](development/first-stop-timeout.json)
retains its original failure and explicitly discloses the older manual runner
binary's absence.
