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
