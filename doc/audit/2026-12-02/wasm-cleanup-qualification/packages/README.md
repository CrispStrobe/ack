# Verified packages from ACK source 8ae423cd

These are the exact nested package ZIPs downloaded from
[Wasm run 46758550996, artifact 15555147087](https://github.com/CrispStrobe/ack/actions/runs/46758550996/artifacts/15555147087).
They are retained qualification artifacts, not a separately published release.
Their manifests bind clean source
`8ae423cd8371c491ec2c30a438981b75627638c7` and source inventory
`2604b3ed14bef760b7b7561f1de47368bac05bf643a04bffdb066a2a40e83f28`.

| File | Bytes | SHA-256 |
| --- | ---: | --- |
| `ack-wasm-8ae423cd.zip` | 11,490,598 | `62a5b3a2eb6b7ec09969b144d055d7f3894672276e9fb9938ebc9d6089a01da5` |
| `ack-wasm-linuxmips-8ae423cd.zip` | 1,705,409 | `72c94edb836a6ec7a892346faafd00774772e6e89eefadc1816d29bd76714674` |

The full package contains 146 non-manifest files and 550 decoded target
payloads, covering 148 advertised language/platform pairs on 23 targets.
The independent MIPS-only package contains 58 non-manifest files and 102
decoded payloads, covering seven language/platform pairs. Both packages'
files, decoded payloads and source inventories passed the independent
[package audit](../package-audit/report.json).

The package compiles to the advertised native target formats. The included
CP/M application worker is a separate execution capability; the package does
not execute every target architecture in the browser. Consult its manifest,
the pinned source's `doc/WASM.md` and the current delivery record for the
qualified fixture scope and remaining host/integration gates.
