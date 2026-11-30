# Algol 68: bounded restoration probe, 2026-11-30

This is the initial bounded investigation. The subsequent
[native frontend restoration checkpoint](A68-FRONTEND-RESTORATION-2026-11-30.md)
repairs its observed set-generation failure, executes all five image passes
and emits EM from an actual Algol 68 source. Its target runtime and hosted
frontend remain separately unqualified.

## Decision and exact boundary

The bundled source has a practical native bootstrap route, and the first real
Algol 68 initialization executable has run. It is not yet a working Algol 68
frontend/runtime, and this work adds no advertised native or Wasm language pair.
The probe makes the remaining work concrete instead of treating the historical
Pascal implementation as an automatic exclusion.

Three different programs must be distinguished:

| Component | Purpose | Measured result |
|---|---|---|
| `lang/a68s/util/tailor.p` | Select historical machine and module variants | Compiles for Linux i386 and executes the original tailoring recipes |
| `lang/a68s/cpem/cpem.p` | Specialized **Pascal** compiler used to build A68 | Compiles to native Linux i386 and EM22 artifacts; emits compact EM from the Pascal control fixture |
| A68 `init1`, made from tailored `a68s1lx.p`, `a68sin.p`, `a68sdum.p` and declarations | First of five initialization passes for the **Algol 68** compiler | Compiles, links and executes; writes a 21,988-byte dump |

The positive control prints exactly `A68 bootstrap Pascal\n`. It is a Pascal
program compiled by CPEM. No Algol 68 program has yet been compiled or executed
by this probe. The generated `init1` dump still needs relocation and later-pass
validation; it is not the finished `a68init44` compiler image.

## Reproducible work and evidence

Run [the probe script](../scripts/probe-a68-bootstrap.py) with a native ACK
staging tree and that build's generated EM headers:

```sh
python3 scripts/probe-a68-bootstrap.py \
  --ackdir /absolute/path/to/native/staging \
  --em-headers /absolute/path/to/modules/src/em_data/+em_data_hdr \
  --runner /absolute/path/to/qemu-i386 \
  --emvm /absolute/path/to/native/emvm \
  --workdir /absolute/path/to/probe-output
```

The runner's dynamic-library environment must already be configured if needed.
Commands have 30-second bounds. The script writes source/tool hashes, generated
artifact sizes and hashes, commands, diagnostics and exact output to
`qualification.json`. Its generated files and adaptations stay in the supplied
output directory. No installed compiler or existing language runtime is changed.

The preserved [receipt](audit/2026-11-30/a68-bootstrap/qualification.json.gz)
records 32 commands in a fresh output directory. Its
[index](audit/2026-11-30/a68-bootstrap/index.json) identifies the compressed and
uncompressed hashes and the probe source hash. The receipt is component evidence
from an existing, hashed native staging tree; it is not a clean combined build,
CI result, Wasm test or language-conformance claim.

## Recovered bootstrap contract

CPEM needs `em_spec.h`, `em_pseu.h` and `em_mnem.h` from the generated EM data
headers, plus the surviving `h/em_mes.h` and `h/em_reg.h`. Its `pc_size.h` was
removed in historical commit `0131ca4d466faaf6bafb006894a2ac3e0ded6511`.
[The probe copy](../tests/a68-bootstrap/pc_size.h) preserves its original notice
and size-file definitions.

CPEM's existing `STANDARD` conditional avoids its MARK/RELEASE region-allocation
extension. Bootstrap uses that conditional while retaining the existing
assertion-statement syntax: in the temporary copy only, the accompanying
`{$s+ ...}` becomes `{$s- ...}`. No fake MARK/RELEASE implementation is supplied.
The source's historical permission notices remain intact.

CPEM reads Pascal source from stdin, writes compact EM to its first filename
argument, and reads then replaces its second filename argument with diagnostics.
That control file contains nine sizes, one per line: address, real, file header,
file buffer, maximum set, integer set, word, integer and long. A source-name line
and optional compiler-option lines follow. The tested Linux i386 configuration
is `4, 8, 28, 1024, 32, 4, 4, 4, 4`; `e1.` enables exported procedure names for
the split A68 modules. The non-comma terminator after an option list matters.

PR #69's recovered ISO Pascal frontend was inspected as a separate recent
branch. Its conformance repairs do not implement CPEM's special stack-pointer,
raw allocation, shared-global or exported-inner-procedure extensions. This
probe already bootstraps CPEM with the existing Pascal compiler; it does not
depend on silently substituting the ISO frontend for CPEM.

## Real runtime adaptations and negative controls

The compact EM emitted by historical CPEM uses two older Pascal conventions:

1. Its entry is `m_a_i_n`; current startup expects `_m_a_i_n`.
2. Its `_ini` call passes `(args, globalBase, countAndOffsetTable, mainLB)`.
   Current `lang/pc/libpc/ini.c` takes
   `(args, count, filePointerTable, mainLB)`.

The unadapted fixture fails linking with undefined `__m_a_i_n`. Adapting only
the entry makes it link but produces a target segmentation fault. The
[real startup adapter](../tests/a68-bootstrap/ini-adapter.c) constructs a table
of actual file pointers from the old offsets and invokes current `_ini`; the
fixture then exits zero with exact expected stdout and empty stderr.

The script first runs the native EM optimizer to resolve historical static
`EXC` operations, then decodes and changes the entry/startup symbols. Applying
text edits before that optimizer is unsafe: decoding a multi-argument `CON`
as separate lines changes the line counts on which `EXC` depends. A production
restoration should implement the conventions directly in CPEM or an explicit
compatibility runtime, with independent regression controls.

The same adaptation builds the actual `lx1` and `init1` units from 43,133 and
51,672 bytes of tailored Pascal, respectively. Their compact EM sizes are
12,275 and 12,470 bytes. Linking the existing `pcalls.e` and `getaddr.e` wrappers
produces an executable that reports:

```text
 START DUMP
 DUMPF WRITTEN
 GLOBAL LENGTH      18432 HEAP LENGTH       3544
```

## Remaining work, with the first observed failure

The next historical utility, tailored `cmpdum.p`, currently stops inside CPEM
with `range bound error`, exits 2 and leaves a zero-byte EM file. This failure
is preserved in the receipt. The source also has a missing semicolon after its
`HOFFSET` constant; an exploratory semicolon-only correction did not resolve
the CPEM failure. Neither a working comparator nor a validated relocated image
is claimed.

`lang/a68s/aem/Makefile` defines five initialization executables. Each is run
twice, changing whether its second input is empty, then `cmpdum` identifies
pointer relocations from the two dumps. Later passes consume the preceding
image, with pass 3 additionally reading `syntax`. The final actual frontend
links nine tailored Pascal units (`lx1s1`, `lx2`, `lx4`, `a68s1ce`, `a68s1cg`,
`a68s1md`, `a68s1s1`, `a68s1s2`, `a68s1pa`) plus two EM wrappers. Completing
that graph and verifying generated initialization-image restoration is the
next native milestone.

Dump/restore computes a heap interval from addresses of allocated objects and
identifies pointers by a controlled displacement. Modern Pascal NEW uses
`malloc`; a single successful dump does not establish that its metadata,
allocation order, restored pointers or later DISPOSE operations obey these
assumptions. The paired dump and a later restore must execute correctly before
using the images. These are observable compatibility questions, not grounds
for replacing allocation with success stubs.

The target runtime is another substantial part of the route. Its directory
contains 88 Pascal sources, 21 C sources and 12 EM sources; not all are separate
objects in the old Makefile. Tailoring and module assembly still use removed
machine names and absolute `/proj/em/...` tool paths.
`lang/a68s/liba68s/e.h` embeds frame/file-layout constants, including 44/24/22
frame offsets and an exact `GETTVARSPACE`; `globale.e` also uses the older
Pascal `_ini` convention. These layouts, runtime entry points, collection,
transput, exceptions and target math must be validated against each restored
ABI. The source README historically qualifies 44/24 systems and explicitly
does not qualify the 22 configuration.

## Hosting a real frontend in Wasm

Compiling the C EM interpreter to Wasm and packaging the compiled Pascal/A68
frontend as a virtual file is a reasonable implementation option. It does not
require translating the compiler to C. The existing runner, however, always
supplies `argc=0` and an empty argument vector; the real EM22 CPEM image exits
65 before it can open its control/output files. Its monitor currently exposes
console reads/writes, not named-file open/create, file reads/writes and seeks.
It also intentionally lacks floating-point instructions and only supports
two-byte EM words/pointers with bounded code/data address spaces.

A hosted route therefore needs real argument and virtual-file services, then
measured code/data/heap capacity for the **actual A68 frontend** and its images.
The CPEM EM22 artifact alone fits and proves no corresponding capacity result
for A68. If the eventual frontend needs wider addresses or floating operations,
those interpreter capabilities require their own implementation and controls.
The frontend must then emit the same artifact as the native route, followed by
real linking and target execution tests. Until those steps pass, the correct
catalog boundary remains “restoration in progress,” with this executable
bootstrap evidence linked as the concrete next route.
