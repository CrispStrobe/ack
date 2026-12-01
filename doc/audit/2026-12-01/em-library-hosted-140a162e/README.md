# Independent hosted audit: EM library gate source 140a162e

This archival evidence directory records the downloaded artifact from
[WASM run 46721233919](https://github.com/CrispStrobe/ack/actions/runs/46721233919),
artifact `15536584857`, built from clean source
`140a162e226b9deb968a0846d9f609d5a2609536` for PR #105.
It is not a merge candidate and does not change either implementation PR.

## Completed package and retained-execution audit

`audit.py` independently verifies the GitHub download digest, archive membership,
CRC, all package-file and decoded filesystem-payload hashes, native inventory
linkage, original source bytes, retained target programs, and their recorded
expected-output results. It adapts the already reviewed PR #93 audit to the
explicit new source and artifact identities; older receipts remain unchanged.

| Scope | Verified result |
| --- | --- |
| Download | 194,732,400 bytes; SHA-256 `d6af804a219fa71503f43c395c148c9f4f0c896d8e3585c9b9ae57ac53cd1b24` |
| Full package | 146 files, 550 payloads, 23 targets, 148 language/target pairs |
| Full package ZIP | 11,538,809 bytes; SHA-256 `87bbdb26b9003bc48adfb9d50cdde62e283c988601687efad0e2338bad44378a` |
| Source inventory | 9,119 files; SHA-256 `8c6bc311001a50b82d9b89b3d006a61b572f7739578498ab82c719b7dc139827` |
| Node, Chromium, Firefox, WebKit | Each 592 native-byte comparisons; retained execution records show 408 passed and 184 explicitly unexecuted cells per host |
| Fresh MIPS-only package | 58 files, 102 payloads, seven language/target pairs; 28 native/Node comparisons and checked executions per host |
| Matrix artifact references | 4,200 rehashed; 2,396 direct hosted/native byte comparisons including the isolated MIPS subset |
| Public CP/M compiler contract | 111 retained outputs, 74 hosted/native comparisons |
| Actual editor downloads | 189 verified against the corresponding retained native artifacts |
| Occam runtime rows | 362 checked against pinned fixture membership and expected values, including 250 binary and 90 interpreter-log references |
| Qualification receipts | 91 inventoried and checked for available source/package linkage and result fields |

`audit.json` and the compressed inventories contain the exact checks and
scope. `source-comparison.json` verifies that the closing PR #105 head
`0eeb578394a316568ac47bc220f9539fe01fa67c` changes exactly the three declared
documentation/evidence paths: all 9,117 other entries retain their mode, type
and blob. Its independently computed prospective merge tree on main
`4dde1323` equals the closing head. The package retains its original source
identity; this comparison does not relabel it as a new build.

## Regeneration and remaining gates

The workflow's actual 2,444-member/34-archive regeneration step succeeded.
Independent examination of its retained raw baselines, regenerated outputs,
recipes and normalized package linkage is being preserved in a subsequent
checkpoint. The successful workflow status alone is not that independent audit.

Current-base macOS and consumer checks are still queued at this checkpoint.
Windows and numerical checks have passed. PR #108 has separate process-cleanup
changes and its own ongoing hosted run. Neither PR was merged and `default`
was not moved by this audit.

This is verification of downloaded bytes and retained CI observations, not a
local rerun of compilers or browser execution. The Occam records do not retain
actual stderr, the deleted file-roundtrip result, or underlying terminal/FD
snapshots; their labels and recorded observations are distinguished from raw
bytes in `audit.json`. Native executable hashes are linked through their
inventory, not asserted to have been rehashed when the executable is absent.
Mobile browsers, physical boards, whole-toolchain bootstrap reproducibility,
raw archive timestamps and cross-host byte identity remain outside this result.

## Reproduce the audit

Download artifact `15536584857` from the linked workflow and run:

```sh
python3 audit.py --artifact /path/to/ack-wasm-qualification-140a162e.zip \
  --repository /path/to/ack --output /path/to/audit-results
```

The local Git repository must contain the pinned source and its blobs. The
script verifies the 9,119-file source inventory independently with `git archive`.
The expected original artifact digest is embedded in the audit.
