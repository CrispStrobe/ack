# Local CFI/CFU component evidence and replay

The [local receipt](em-float-int-local.json) and
[safe archive](em-float-int-local.tar.xz) retain the clean-source component
preflight and separately scoped C frontend controls. They do not qualify a
complete SDK, another native host width, or a public browser package.

## Source and observed scope

| Identity | Value |
| --- | --- |
| Candidate | `5438a910a1ca77b0804aff93deb82351a95cc7e6` |
| Complete Git tree | `0b593fd567e4838c912b55fb74fe3bb1d698533d` |
| Canonical source inventory | `4aadb5bae52691a97d5da90e771ce40d42c32ef83e1cb7c83973fdc933fb9a03` |
| Source entries | 11,085 |
| Original host compiler | GCC 14.2.0, Debian `14.2.0-19` |
| Candidate interpreter SHA-256 | `8830264f42c6833710ce5766dfbe729cc002b4799b766662e8cfafbc819e6601` |
| Original installed SDK source | `58095793a2a3d509ef2c5ce62856271aee976450` |
| Original SDK Actions artifact | `16716989944`, `ack-linux-58095793a2a3d509ef2c5ce62856271aee976450` |
| SDK original ZIP SHA-256 | `ad5d8105709bd364388f82ff64ffd136ea64fff766bac3f16f0ba13fad6697f5` |

The original clean regression passed **1,320 checks**: **1,191 candidate
cases** and **129 predecessor observations**. The independent retained
verifier checks all **4,361 fixture files**, **18,693 oracle rows**, **133
oracle profiles**, and **52 literal anchors**. The case set includes checked,
masked and unchecked execution, plain and both compact-optimizer routes,
invalid-width refusals, transport, masks, stack effects, warning flags,
function-result state and first-trap behavior.

The interpreter and its dependency closure use fatal
`-fsanitize=undefined,float-cast-overflow`, with
`-fno-sanitize-recover=all`: all **49 linked translation units** have matching
original fingerprints. Both compact optimizers are rebuilt without
sanitizers. Encoder, decoder, assembler and preprocessor come from the
identified installed SDK. The archive retains all **103 object fingerprints**
and their observed object hashes, with object bodies omitted.

The local build was incremental. The exact clean build receipt and all
commands actually issued are preserved. Cached object fingerprints retain
the source, header and command identities for units not recompiled in that
invocation. The replay below uses a fresh output directory and therefore
does not reuse these local objects.

## Frontend evidence and the historical receipt limitation

The ordinary C89 controls passed **96 casts** and **six wrong-byte controls**
over EM22, EM24 and EM44 at `-O0` and `-O1`. Decoded compact EM identifies
CFI for signed casts, CFU for unsigned casts, and the expected source and
destination widths. The sources check default `int`, `long`, pointer,
binary32 and binary64 sizes; they make no `long long` claim.

Standard C startup executes `SIM 1336`, masking conversion errors even in
an image linked with `-+t`. Its **24 selected predecessor observations**
also pass. A separate set of **24 C-plus-EM-helper controls** clears the
mask and checks `LIM == 0` before each signed boundary cast. The candidate
passes all 24. The predecessor traps on all 12 positive maximum-plus-fraction
cases and continues passing the 12 negative minimum-minus-fraction cases.
Together, the retained frontend evidence contains **126 candidate runs**
and **48 predecessor observations**.

The ordinary controls refer to the earlier component build-receipt digest
`1f388952d3fc4d4717f26c3c1d4cbfc606fb70d5be34b6f8fd54e2b69580ab46`.
That receipt body was overwritten by the exact clean-source rebuild and is
**not available**. It is not reconstructed or replaced in the historical
report. The interpreter binary hash is identical, and 45 of 46 recorded
interpreter/dependency source hashes match the clean receipt. The sole
difference is a verified comment-only edit in `util/int/stack.c`; the
archive retains both Git source versions and their exact diff. This binds
the ordinary controls as scoped compatibility evidence, without asserting
that their unavailable earlier receipt was audited. The unmasked controls
and the complete regression directly name the retained clean build receipt.

The first unmasked diagnostic oracle expected lowercase `conversion error`;
the actual interpreter message is `Conversion error`. Its initial receipt,
fixture and diagnostic observation are retained, together with the corrected
successful replay. No compiler, runtime, or C input changed for that correction.

## Archive contents and omissions

Original byte sequences and paths in reports are preserved. Historical
commands name `/workspace/scratch/3ce6032d9e53/ack`; the source checkout was
later moved to `/tmp/ack-float-int/source` with the old path as a symlink.
Neither path is rewritten in the retained receipts.

The archive contains:

- `build/`: the original `build_components.py`, clean build receipt and log,
  generated files, original object fingerprints/hashes, parser provenance,
  and the historical frontend source comparison.
- `regression/`: the original qualification report and all readable EM,
  original compact inputs, optimized compact files and linked images.
- `frontend/`: original scripts, sources, compact/decoded EM, images,
  process observations and original hashes, including the initial oracle correction.
- `sdk/`: the original SDK source/manifest identities, the 16 selected startup,
  library and descriptor inputs, and the prior installed SDK audit establishing
  the package used as input.
- `manifest.json`: an inventory of every retained file with its original
  origin, size and digest.

No raw interpreter core bodies are retained. Native regression reports keep
only numeric trap-header fields; frontend reports keep predecessor core
hashes and lengths. Compiled object bodies are omitted. Retained verification
cannot re-read those bodies. The ad-hoc 26,892-comparison note is outside
this bundle because its inline script was not retained; it is not presented
as a reproducible check here.

The parser/scanner provenance names the existing
`doc/audit/2026-12-13/em64-ciu-local.tar.xz`, SHA-256
`3ea3df00b364dd22d35d2df73e047e373a14b5c3675c52409447dfaa08752566`.
The component recipe checks the current `mktab.y` and `scan.l` hashes before
reusing its original `bison.c`, `bison.h`, and `flex.yy.c`. The archive
retains their original receipt and matching inputs/outputs. The candidate
optimizer pattern table is generated afresh; historical `patterns` equality
is not assumed.

## Verify the retained evidence

Use Python 3.11 or newer and an ACK Git checkout containing the candidate
and the older SDK source revision above. The source checkout may be at
another revision for this read-only retained verification: the verifier
reads immutable Git objects for the named candidate. It writes no files
inside the source checkout.

```sh
ack_audit=/path/to/doc/audit/2026-12-14
ack_source=/path/to/ack
python3 -B "$ack_audit/verify-em-float-int-local.py" \
  --source "$ack_source" \
  --archive "$ack_audit/em-float-int-local.tar.xz" \
  --native-verifier "$ack_audit/verify-em-float-int-native.py"
```

This verifies the complete source inventory, archive hashes, original
fixture bytes, independent numeric oracles and runtime contracts, build
source/header fingerprints, parser provenance and recorded frontend
expectations. It does **not** rebuild the compiler, execute an interpreter,
or inspect omitted original core/object bodies. The receipt is bound to the
exact verifier versions named in it.

## Fresh component and regression execution

Choose a clean checkout at the exact candidate and a **new output directory
outside it**. Keep the existing source archive and original evidence unchanged.
The recipe requires Python, GCC with UBSan support, `awk`, and `luatex` for
the repository's Lua generators. It uses the previously verified Linux
x86-64 SDK identified above; obtain and verify that SDK using its own audit.

```sh
ack_audit=/path/to/doc/audit/2026-12-14
ack_source=/path/to/clean/ack-5438a910
ack_sdk=/path/to/extracted/original/ack
ack_work=/path/to/new/output-outside-the-source
mkdir -p "$ack_work"
tar -xJf "$ack_audit/em-float-int-local.tar.xz" \
  -C "$ack_work" build/build_components.py
python3 -B "$ack_work/build/build_components.py" \
  --source "$ack_source" --sdk "$ack_sdk" \
  --output "$ack_work/components"
python3 -B "$ack_source/tests/wide-integers/em-float-int.py" \
  --staging "$ack_work/components/staging" \
  --baseline-interpreter "$ack_sdk/lib/ack/em_int" \
  --output "$ack_work/regression"
```

This is the bounded component build used for the preflight, not a full ACK
build. A different compiler version or directory can change host binary
hashes, including debug paths. Treat the resulting files and reports as a
**new execution** with their own identities; do not overwrite or relabel
the historical receipt. The regression records source identity before and
after execution and rejects source changes.

## Fresh frontend execution with configurable paths

The archived frontend scripts retain their original absolute path constants.
Do not edit those originals and then present their output as historical
evidence. The [preparation utility](prepare-em-float-int-frontend.py)
creates copies in a new external directory, replaces only the explicit
SDK/interpreter/build-receipt paths, and records the original and new script
hashes. It verifies the clean candidate, SDK input tools and current component
binary first. Preparation itself runs no tests.

```sh
python3 -B "$ack_audit/prepare-em-float-int-frontend.py" \
  --source "$ack_source" --sdk "$ack_sdk" \
  --components "$ack_work/components" \
  --output "$ack_work/frontend"
python3 -B "$ack_work/frontend/run_frontend_controls.py"
python3 -B "$ack_work/frontend/run_unmasked_controls.py"
```

The first script produces 102 ordinary/default-startup controls. The second
adds 24 explicit unmasked controls and uses the first script's newly written
receipt. Both use a one-million-instruction budget and bounded subprocess
timeouts. They preserve command/source/tool/image identities and remove raw
cores after recording their hashes. The new clean build receipt directly
binds both replays; it does not repair the missing historical receipt body.
