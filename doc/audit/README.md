# Retained audit evidence

Reports, manifests, checksums, and replay tools are kept beside each audit.
The split DOS386, DOS86, and MINIX68K replay archives are available in the
[pre-cleanup Git snapshot](https://github.com/CrispStrobe/ack/tree/9b55e186f8566b164ab7a854d8b26efef58e69f0/doc/audit/2026-12-03).
The archive manifests still identify the exact ordered parts and assembled bytes.

| Audit | Archive manifest | Parts |
| --- | --- | ---: |
| DOS386 remote matrix | [archive-parts.json](2026-12-03/dos386-matrix/remote-51c3e61b/archive-parts.json) | 8 |
| DOS86 remote matrix | [archive-parts.json](2026-12-03/dos86-matrix/remote-7da0314f/archive-parts.json) | 5 |
| MINIX68K local pilot | [retention.json](2026-12-03/minix68k-pilot/local-de76f10e/retention.json) | 5 |

To run the historical replay commands with their original file paths, create a
detached worktree from a clone containing the snapshot and its source history:

```sh
git worktree add --detach ../ack-audit-replay 9b55e186f8566b164ab7a854d8b26efef58e69f0
cd ../ack-audit-replay
```

On macOS, set `TMPDIR` to its physical path before running the historical
DOS86 and DOS386 replays. Their path checks compare the temporary directory
with resolved file paths.

```sh
export TMPDIR="$(cd "${TMPDIR:-/tmp}" && pwd -P)"
```

For new audits, keep large generated bundles in durable artifact storage.
Record the retrieval location, byte count, SHA-256, source commit, and original
workflow and artifact IDs when applicable. Keep fixtures used by current tests
and CI in the checkout. Published SDK packages belong with their release assets.

When a full audit depends on the original Actions ZIP, archive the exact
download before it expires. Verify it against GitHub's artifact digest and
record the producing run attempt alongside the artifact ID. Give any selected
or repacked replay bundle its own checksum and describe what it contains.
