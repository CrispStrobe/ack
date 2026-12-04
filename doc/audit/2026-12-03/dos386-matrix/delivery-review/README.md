# DOS386 completed delivery — 3 December 2026

PR [#126](https://github.com/CrispStrobe/ack/pull/126) merged as
`ea20570b4f8c89230c24812a943c06126b7b3759`. Its tree is exactly the reviewed
`384452e5` candidate tree. Both remote `main` and `default` were then verified
at the merge; default advanced without force and with the expected previous SHA.

The [delivery receipt](completed-delivery.json) binds all 7,999 unchanged
implementation entries to qualified source `51c3e61b`, the reviewed candidate
and the merge. All five applicable jobs passed at that implementation source.
No later documentation-only commit is represented as a new compiler build.

A fresh independent [retained replay](fresh-retained-replay.json.gz) verified
all 24,476 files, 455,835,425 raw bytes and permission modes from eight archive
parts. The deep checks passed for all 364 DOS observations, real controls,
the remote Occam gate, package/EM regeneration, isolated MIPS and predecessor
package comparisons. Its 10,686-member read-set exactly matches the existing
[retained read-set](../audit/full-retained-replay/required-original-members.json).
The [auditor instructions](../audit/README.md) reproduce this check with a fresh
output directory. This is a new retained-byte review, not new guest execution.

The original failed local Occam attempts remain failed observations. The
source-bound compiler package and published release retain their identities.
The matrix continues to report 132 explicit unexecuted cells per full host;
the separately scoped MINIX68K C pilot cannot promote those cells by itself.
