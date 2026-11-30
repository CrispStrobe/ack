# Integer scanner native before/after evidence

The [receipt](native-before-after.json) compares production sources at:

- Baseline: `5ae409d220c5af8ed5e9cad5291fbf6a59e7e54b`.
- Candidate: `d8952999d1a78b816b1d2c5fe4118aa2fb59b38f`.

Both runs use the candidate's identical regression fixture and adapter. The
adapter includes the actual `sscanf`, `vfscanf`, and `fscanf` implementations;
the repository's `strtol` family is compiled under renamed symbols. The scanner,
wrappers, conversion routines, and fixtures are materialized with `git show` at
the recorded commits. Working-tree implementation changes cannot affect this
comparison.

| Execution | Baseline | Candidate |
| --- | --- | --- |
| Full fixture | [611 failures in 1,324 checks](baseline-full.stdout), exit 1 | [1,324 checks passed](candidate-full.stdout), exit 0 |
| [Minimal reproduction](minimal.c): 600 zeroes followed by `1Z` | [Value 0, count 512, next byte `0`](baseline-minimal.stdout), exit 1 | [Value 1, count 601, next byte `Z`](candidate-minimal.stdout), exit 0 |

The full fixture prints its first sixteen failed assertions and the total
failure count. The minimal case separately exposes the successful conversion of
only a prefix in the baseline.

These executions used native Linux x86-64, GCC 14.2.0, and the actual LP64 ABI:
4-byte `int`, 8-byte `long`, 8-byte pointers, and 8-byte `long long`. ASan and UBSan
were enabled with immediate failure; LeakSanitizer was disabled. Floating scanf
was disabled in this scoped comparison. Each process had a 60-second bound.
All executions had empty stderr, no timeout, and no leftover test files in their
private working directories. These results do not claim target execution or
execution under a 16-bit ABI.

## Reproduce

From the repository root:

```sh
python3 doc/audit/2026-11-30/scanner/capture-native.py
```

The script also locates the repository when invoked from another directory.
Use `--candidate-ref` or `--baseline-ref` to select explicit alternative commits;
`--cc` selects the compiler command. The default commits are pinned above.
An executable compiler probe determines the actual ABI widths before building
the scanner fixtures.

All regenerated snapshots, binaries, logs, and the new `before-after.json` go
under `.obj/scanner-native-evidence/`. No tracked source, Git index, or ref is
changed. The script requires a failing baseline, a passing candidate, identical
full-fixture check counts, exact minimal-case output, empty runtime stderr, no
timeouts, and complete temporary-file cleanup. A sanitizer failure cannot serve
as the expected baseline failure.

The retained JSON includes exact commands, compiler identity, commit/tree/blob
identities, all compiled source and fixture hashes, executable hashes, stdout,
stderr, status, timing, and log hashes. Binary hashes and timings can differ on
another host or path; behavioral expectations and source identities remain
explicit. Binaries and materialized source copies are intentionally excluded
from this committed evidence directory.

## Qualification checkpoints

The [repair report](../../../SCANF-INTEGER-FIELDS-2026-11-30.md) explains the
implementation and its limits. The original scanner qualification at
`3c045fa4` and the later combined qualification at `7b60771b` remain separate:

| Evidence | Original scanner candidate | Combined integration |
| --- | --- | --- |
| Six workflows and nine active jobs | [3c045fa4](qualification-3c045fa4.json) | [7b60771b](qualification-7b60771b.json) |
| Downloaded compiler packages | [3c045fa4](packages-3c045fa4.json) | [7b60771b](packages-7b60771b.json) |
| Linux relocation receipt | [3c045fa4](relocation-3c045fa4.json) | [7b60771b](relocation-7b60771b.json) |
| Independent relocation verification | [3c045fa4](relocation-verification-3c045fa4.json) | [7b60771b](relocation-verification-7b60771b.json) |
| Archived target binaries and outputs | [3c045fa4](runtime-3c045fa4.json) | [7b60771b](runtime-7b60771b.json) |

The [integration merge](integration-merge-7b60771b.json) has the combined
candidate's exact tree. The [closing content identity](closing-content-identity.json)
preserves all 7,233 Git entries at documentation checkpoint `c7db2828` outside
the declared documentation paths. The subsequent PR #26 merge is recorded as
a [separate four-path delta](later-integration-7262fb55.json); it is outside
these qualification runs.
