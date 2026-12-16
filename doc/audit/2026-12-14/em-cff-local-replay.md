# CFF component preflight

The [local receipt](em-cff-local.json) records a clean component preflight of
the same complete tree as reviewed head
`58095793a2a3d509ef2c5ce62856271aee976450`, tree
`7ccc7d10409f4d266a79a97a4eada37df435f236`. The local commit has a different
history but identical file contents. This receipt does not substitute for
the full hosted build, native ABI profiles, installed SDK or browser checks.

The [retained archive](em-cff-local.tar.xz) has SHA-256
`e5df8fb37f4a5d8bc37a1dd8a58d813392e086accfbeb873ddea41c4d7a34c58`
and contains 266,884 bytes. Its 2,658 members include the build script and
receipts, all 882 source/compact/image fixture triples, regression output,
original and corrected probes, and the independent helper comparisons.
Interpreter core bodies are omitted.

## Scope and results

All 44 interpreter translation units and five `em_data`/`em_hostio`
dependencies were compiled with fatal undefined-behavior and
float-cast-overflow sanitizers. Both compact optimizers were rebuilt without
sanitizers. Opcode headers, dispatch switches, messages and the current
optimizer pattern table were generated afresh. The retained Bison/Flex
parser output was reused only after checking the original generator inputs
and generated-file hashes. The encoder, decoder, assembler and preprocessor
came from the independently verified `43006686` Linux SDK.

The combined preflight passed 927 checks: 816 current runtime cases and
111 predecessor observations. Each of EM22, EM24 and EM44 contributes 272
current cases. The report retains 7,332 exact rational oracle rows,
22 literal anchors, 36 floating-shadow warning contracts and 423 fatal
contracts. The 882 fixtures include 66 predecessor-optimizer images.

A separately retained earlier component compatibility run passed all 936
CIF/CUF cases. Its source state is recorded explicitly and predates the
final documentation and public-runner changes. Independent helper checks
also compare the narrowing algorithm and test oracle to a separately
written rational/binary-search oracle on 16,724 values. These helper checks
do not imply execution through the complete interpreter or any browser.

## Repeating the component preflight

Use a clean checkout of the reviewed source and a fresh scratch directory.
The archive's `build_components.py` accepts explicit source, output and SDK
paths. It requires GCC, Python 3, LuaTeX and `awk`; it does not perform a full
ACK build. Set `source`, `scratch` and `sdk` to those local directories, with
`sdk` pointing to the verified predecessor installation. Set `audit` to this
document's directory in a later documentation checkout or an external copy
of the archive, then run:

```sh
tar -xJf "$audit/em-cff-local.tar.xz" \
  -C "$scratch" build_components.py
python3 "$scratch/build_components.py" \
  --source "$source" --output "$scratch/components" --sdk "$sdk"
python3 "$source/tests/wide-integers/em-float-convert.py" \
  --staging "$scratch/components/staging" \
  --baseline-interpreter "$sdk/lib/ack/em_int" \
  --baseline-staging "$sdk" --output "$scratch/cff"
```

The implementation commit does not contain this later receipt. Keep the
archive and generated output outside the reviewed source checkout so that
the regression can report its clean source identity.

Compiler versions and absolute build paths may change binary hashes in a
fresh preflight. Compare the source identity, fixture dictionaries, runtime
contracts and exact byte expectations separately from the original tool
hashes. Preserve the newly generated receipts with their own provenance.
