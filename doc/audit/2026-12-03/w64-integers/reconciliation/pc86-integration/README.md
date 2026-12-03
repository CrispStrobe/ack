# W64 / SC01 / PC86 integration qualification

Published candidate `2bb507e47fb596ac3484b3312cafc6d5ddc727f9`, tree
`beb057a9e7f3204e1446e94450f2329f678ad632`, combines the earlier W64 source
`a8e10344` with SC01 dependency `1674d257`. Its parents and the separately
identified synthetic PR checkout are retained in [source-composition.json](source-composition.json).

This checkpoint saves the reviewed source composition and independent artifact
auditors before the fresh CI result. It does not assert a completed run or
identify the synthetic checkout as the push commit.

The original sixteen W64 implementation/test/workflow blobs and twenty-six
audit files are unchanged from `a8e10344`. All seven incoming implementation
and workflow blobs exactly match SC01 `1674d257`, including the PC86 route,
129 metadata controls and regular hosted PC86 boot execution argument.

- [Published candidate](published-candidate.json) records the durable branch checkpoint.
- [SC01/PC86 composition](sc01-pc86-composition.json) retains the focused integration boundary.
- [Package/layout auditor](verify-hosted-artifact.py) checks actual package members,
  decoded descriptors, 46 positive links and 46 intended frontend refusals.
- [Target-matrix auditor](review-target-matrix.py) requires exact source and artifact
  identities and inspects raw retained compilation/execution evidence.
- [PC86 auditor](review-pc86.py) checks the source-bound public package and all 25
  external-EM receipts, including the three PC86 console digests. It explicitly
  does not replay raw external-EM PC86 images/stdout.
- [Historical negative control](pc86-historical-negative-control.json) records
  refusal of the earlier four-route package by the new five-route auditor.
- [MINIX next-increment review](minix-next-increment.json) is readiness information,
  not a new pilot qualification or part of these W64 execution results.

Normal push gates: [Linux](https://github.com/CrispStrobe/ack/actions/runs/47157505082),
[numerical](https://github.com/CrispStrobe/ack/actions/runs/47157505263),
[consumers](https://github.com/CrispStrobe/ack/actions/runs/47157505018) and
[full Wasm](https://github.com/CrispStrobe/ack/actions/runs/47157505095).
Native macOS/Windows use their separately recorded PR checkout in
[47157527451](https://github.com/CrispStrobe/ack/actions/runs/47157527451).
Results and raw receipts will be added after completion.

Wide integer execution remains bounded to the native i386/m68020 C fixtures.
Full-interpreter integer64, wider addresses, native64 outputs and broader
consumer integration remain open.
