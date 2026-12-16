# CFI/CFU native host-width audit

The [qualification receipt](em-float-int-native.json) independently verifies
the original long32 and long64 artifacts from
[run 49227404352](https://github.com/CrispStrobe/ack/actions/runs/49227404352).
It qualifies the full-interpreter [CFI/CFU contract](../../EM-FLOAT-INTEGER-CONVERSIONS.md)
on EM22, EM24 and EM44. The installed SDK, public worker/browser execution
and release packages have separate gates.

## Source and results

Reviewed head `5438a910a1ca77b0804aff93deb82351a95cc7e6` and synthetic checkout
`11b85a9e9ca101764b24e9c26758e5431453287d` have complete tree
`0b593fd567e4838c912b55fb74fe3bb1d698533d`. All 11,085 source entries match
canonical inventory SHA-256
`4aadb5bae52691a97d5da90e771ce40d42c32ef83e1cb7c83973fdc933fb9a03`.

| Native profile | Job | Original artifact | Verified checks | Current fixtures | Historical checks |
| --- | ---: | ---: | ---: | ---: | ---: |
| 32-bit host long | 151442999870 | 16724240511 | 1,320 | 1,191 | 129 |
| 64-bit host long | 151443000318 | 16723018380 | 1,320 | 1,191 | 129 |

Each job passed all 26 steps. The other run, `49227404926`, also completed
successfully for the same head and synthetic checkout. The metadata retains
that distinction; its artifact bytes are not substituted for the selected run.

The independent verifier checks all 4,361 readable, encoded, optimized and
linked fixture files per host, all 1,191 runtime contracts, the actual image
model/TEST bits, and exact masks, function-result state, stack effects and
floating-shadow warnings. It recomputes 18,693 oracle rows in 133 profiles
and all 52 literal anchors using Python's independent IEEE decoder and
unbounded integers. The 1,191 fixture and runtime dictionaries, original
encoded inputs, oracle rows and anchors are identical between hosts.

Each host's report contains 516 fatal register observations, including 45
with the conversion mask set. The acceptance inventory also checks 45 FRA
warning expectations, 72 floating-shadow warning expectations and 507
explicit trap-stack contracts. Every malformed-width failure occurs before
a floating operand read.

The retained parser probe reports actual 32-bit or 64-bit `long`; its ELF
bytes independently identify i386 or x86-64. The workflow separately checks
the ELF class of the current and predecessor `em_ass` and `em_int` binaries.
Those tools are absent from this artifact: their class evidence is the
successful explicit workflow check, and their hashes are original job
observations cross-checked against the source-bound unsigned suite.

The native predecessor is `55b684ba37ca87bd9177c588c2a19c7ab48295f1`, tree
`d0766408d10ca0b7bc69152862f90a0021b9b1c1`. Its complete 9,746-entry inventory
independently matches
`8ca498e6455d2e3d1876d5a319ccac40a85508c0f53d5577d04fa310903c3a3a`.
The 129 historical checks retain that source and each host's interpreter
hash. They are separate from the earlier local observations using the
CFF SDK at `58095793`.

## Original downloads and retained evidence

| Original ZIP | Bytes | SHA-256 |
| --- | ---: | --- |
| Long32, artifact 16724240511 | 27,037,642 | `c7e23565cbc58515adf8c1969e4045e8021ca1acf549736100aebcd12345a84e` |
| Long64, artifact 16723018380 | 27,036,524 | `c0dd2a886db6af0934a812501537cae35aa161cba0709841586a71d9a239f679` |

The [safe bundle](em-float-int-native-reports.tar.xz) retains 4,367 original
members per host, plus metadata, manifests, the qualification receipt and
the verifier. Its [bundle receipt](em-float-int-native-bundle.json) verifies
all 8,740 archive entries after compression. The archive is 1,246,104 bytes
with SHA-256
`b998d929fd40c6233c4b430e875b865d3be800351a913be8c137587350ad2818`.

No raw core payload is retained. The CFI/CFU suite removed its cores after
recording only numeric trap-header fields. Each original ZIP also contained
255 cores from other suites; those members are excluded. The retained
unsigned-suite report provides source/tool provenance only: this audit does
not independently requalify its wider numeric cases.

## Reproduce the original-artifact audit

From an ACK checkout, obtain the three source objects and extract the retained
metadata. GitHub artifact downloads require an authenticated read interface.

```sh
git fetch origin 5438a910a1ca77b0804aff93deb82351a95cc7e6
git fetch origin 11b85a9e9ca101764b24e9c26758e5431453287d
git fetch origin 55b684ba37ca87bd9177c588c2a19c7ab48295f1
ack_native_audit_dir=$(mktemp -d)
tar -xJf doc/audit/2026-12-14/em-float-int-native-reports.tar.xz -C "$ack_native_audit_dir"
gh api /repos/CrispStrobe/ack/actions/artifacts/16724240511/zip > "$ack_native_audit_dir/em-float-int-native-reports/32.zip"
gh api /repos/CrispStrobe/ack/actions/artifacts/16723018380/zip > "$ack_native_audit_dir/em-float-int-native-reports/64.zip"
python3 doc/audit/2026-12-14/verify-em-float-int-native.py \
  "$ack_native_audit_dir/em-float-int-native-reports" \
  --output "$ack_native_audit_dir/reverified-native.json"
```

This repeats original ZIP digest/length verification, source tree/inventory
binding, actual host-width evidence and the independent report audit.
Remove the temporary original ZIPs afterward; they contain the omitted
older-suite core files.

To check the retained subset without downloading the originals, first verify
the safe archive against its bundle receipt, then use the verifier's
`verify_report(report, read_file, baseline=True)` API on each extracted
`32/em-float-int/` and `64/em-float-int/` directory. The supplied
`BUNDLE-MANIFEST.json` hashes every retained file. Such an offline check
validates retained bytes and reports; it does not repeat the original ZIP
download verification.
