# Windows qualification for the i51 volatile-setjmp repair

This receipt is bound to repair source
`b215e92cc0cce317ff869a13d366da1a9bcb7e85`, tree
`6061053d93bc2147804d7acb6f77fe0280b195cb`. The successful Windows job
[`144567321088`](https://github.com/CrispStrobe/ack/actions/runs/47194117116/job/144567321088)
used prospective PR checkout `5a30f8e377aac62df5bcdbce6ca5ab4f60af6a1e`, whose
parents are `86472a911` and `b215e92` and whose tree equals the repair tree.
This is distinct from the later documentation/evidence checkpoint and from
the newer combined W64/EM64 candidates.

The independent audit passes: all 9,643 tracked entries match the repair Git
blobs (9,635 file hashes and eight symlink targets); 562 retained source
records were rehashed, with 90 passing source cells, 37 passing comparisons
and 18 passing archive-padding controls. The source inventory honestly reports
`dirty: true` because of the generated untracked `ack-setup.exe`. Its bytes
match the delivered installer and both checksum-file entries verify. No
tracked mismatch or additional untracked source was found.

`windows-review.json` retains the complete binding, counts, artifact IDs,
digests and limitations. `windows-diagnostics.zip` preserves the raw source
inventory and diagnostic outputs. The installer manifest and checksum file
are retained separately; the 3,638,069-byte installer ZIP is identified by
artifact `15772207203` and SHA-256
`a677ee1717327ea4757e267f730634d017799237024c8b6d168639f21570ea68`.
It is a CI artifact, not a newly published release or an installation test.

To repeat the audit, obtain that exact installer artifact as
`windows-installer.zip` beside these files, then run:

```sh
python3 review-windows.py --repository /absolute/ack-checkout
```

The checkout must contain the exact repair Git objects; its worktree need not
be switched. The audit reads Git blobs and archive bytes without executing the
installer. Job-log retrieval failed twice with connector transport errors;
the source inventory, installer manifest, Git commit metadata and complete
tracked-file comparison independently establish the actual checkout binding.

## Remaining gates

At 20:59:44 UTC (21:59:44 CET) on 3 December 2026, repair-source Linux,
numerical and both consumer runs have passed. Native Mac job `144567320432`
is still queued. Full Wasm run `47194037314` is still executing the complete
four-host matrix at step 51, with no failed step observed. The duplicate PR
numerical run remains in progress; its push counterpart has passed.

**Integration gates are not complete.** This Windows binding does not qualify
the pending Mac/Wasm execution, Windows installation, a native Windows full
interpreter, or newer #134/#149 combined-source changes.
