# Integer printf evidence

The minimal before/after record compares production `doprnt.c` from
`126d56ecb2cf87861b05ce50e881b27622e0fb9c` and
`29814fa08ac7a771e600641783983bad63d2067a`. Both use unchanged production
`icompute.c` and one native probe. Raw output, sanitizer diagnostics,
commands, exit statuses, and source/fixture hashes are retained in
`minimal-before-after.json` and its adjacent logs.

To reproduce, extract the desired `doprnt.c` into a private build directory
using `git show <revision>:lang/cem/libcc.ansi/core/printf/doprnt.c`. Compile
`minimal.c` with that directory first on the include path and
`lang/cem/libcc.ansi/core/printf` second, using the sanitizer flags recorded
in the receipt. Running without arguments checks precision; the `minimum`
argument isolates signed-minimum arithmetic. The expected baseline exit
status is 1 in each mode; the repaired implementation returns 0.

The independent review under `native-review/` compares the repaired
production formatter with host `snprintf` and separately checks callback
failure boundaries. Its source uses the production printf directory as an
include path. The receipt records the original execution paths and exact
source hashes; those paths can be replaced with the current checkout when
replaying. The binary is reproducible from the retained source and command;
its original hash is recorded, but the executable is not stored in Git.

All of these local records are Linux LP64 checks with host varargs adaptation.
They are separate from actual ACK target builds and executions. See the
[follow-up report](../../../INTEGER-PRINTF-2026-11-30.md) for qualification
status and remaining limits.

## Completed remote qualification

[qualification.json](qualification.json) identifies the six successful
workflows and nine active jobs for candidate
`eb8c7e6686d8a16eb1bac75a5ed7ca06765d16cf`, tree
`df664b900111b76a34002b490b119453b2875a22`. The synthetic PR checkout has
the same entire source tree. Detailed observations and original job URLs
are in [host-qualification.json](host-qualification.json),
[runtime-qualification.json](runtime-qualification.json), and
[compile-qualification.json](compile-qualification.json).

All nine complete successful job logs are retained as individual `.log.xz`
files under [job-logs/](job-logs/). The [manifest](job-logs/manifest.json)
records compressed and original sizes and SHA-256 hashes, source receipts,
job URLs, and successful decompression comparisons. Decompress with
`xz -dc job-logs/job-<id>.log.xz` from this directory, or Python's standard
`lzma` module. Original `job-*.log` paths in the detailed receipts name the
downloaded working copies; these compressed copies preserve those exact
bytes, including original newlines and BOMs. Four adjacent summary logs
retain the compact DOS/CP/M result extracts.

The six `*-verification.json` records listed in the qualification record
bind downloaded artifacts to provider IDs, CRCs, source identities, file
sizes, and hashes. The full [relocation.json](relocation.json) additionally
preserves the Linux package's bounded 32-link/16-execution receipt, including
staging hiding/restoration and individual command identities. Package and
target executables remain downloadable workflow artifacts rather than Git
payloads; their successful local byte inspections are recorded separately
from the original CI executions.

[closing-content-identity.json](closing-content-identity.json) verifies the
immutable documentation checkpoint against the qualified candidate. Every
entry outside `README.md`, `PLAN.md`, and `doc/` is identical, including file
modes and Git object identities. The small later commit adding this receipt
and its links remains within those same documentation paths.
