# Candidate macOS and Windows qualification

[Native run 46936223826](https://github.com/CrispStrobe/ack/actions/runs/46936223826)
passed on prospective merge `af50756e0d7920d4670487e0462517520c935183`.
Both host checkout logs independently identify that revision. Its complete
Git tree, `31c00ba989fa2047a400f3ed568d51a9216e86bf`, is exactly the tree of
candidate `4824d11ee55cde078fabeabac2f33cccf014ff18`.

| Gate | Actual result |
| --- | --- |
| [macOS 143658518974](https://github.com/CrispStrobe/ack/actions/runs/46936223826/job/143658518974) | Successful; all 11 actual steps passed; completed 18:26:42 UTC |
| [Windows 143658519584](https://github.com/CrispStrobe/ack/actions/runs/46936223826/job/143658519584) | Successful; all 11 actual steps passed; completed 18:34:17 UTC; installer independently audited |
| Linux in this PR run | Intentionally skipped; candidate Linux qualification is the separate successful push job |

`native-qualification-summary.json` and `native-final-metadata.json` retain
the final job/workflow conclusions. Initially lagging Windows step details
settled at 18:38:59 UTC; `native-steps-settled.json` records all 11 steps
successful on each host. Final-log retrieval failed with `Transport closed`,
so unavailable per-test counts are not inferred. Both actual
checkouts were already verified from earlier live logs, retained separately.

## Windows installer byte audit

The downloaded [artifact 15639434860](https://github.com/CrispStrobe/ack/actions/runs/46936223826/artifacts/15639434860)
is 3,646,441 bytes with SHA-256
`e8bba5828958f6ee3f2fa310ed8b3d75074fd8e0726e6546be834a0d24b17ea4`.
The independent verifier checks the API digest/size, all ZIP CRCs and exact
three-file membership, checksum completeness, installer size/hash, manifest
source/tree/time/URL, and PE header/machine `0x8664` for x86-64.

The installer itself is 3,716,450 bytes with SHA-256
`f2ececff4f2efd8fa87dc20fbfdc95fa73ba640ee69859a0ea7b3f79909f0181`.
Its manifest and checksum file retain their original Windows CRLF bytes beside
the audit result and raw artifact metadata. This verifies a CI-built installer; the audit did not
install or execute it.

Replay from an ACK checkout containing the candidate and prospective merge:

```sh
python3 verify-windows-package.py \
  --repo /path/to/ack \
  --artifact /path/to/ack-windows-af50756e.zip \
  --metadata windows-artifact-metadata.json \
  --output /path/to/replayed-windows-audit
```

All seven applicable candidate jobs were successful before #121 merged.
The exact job inventory is in [final-ci.json](../final-ci.json). The resulting
main `d2da1324` has the same complete tree; its new builds and package
publication retain their own revision and qualification boundary.
