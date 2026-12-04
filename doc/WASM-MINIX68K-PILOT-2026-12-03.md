# Bounded MINIX68K C application pilot

The [batched continuation](https://github.com/CrispStrobe/ack/pull/168)
combines the original pilot with the corrected ACK driver. The historical
runner and harness at `de76f10e` executed four C cases, 29 independent controls
and two process-cleanup controls. The original driver treated both explicit
optimization flags as level one. The four executions produced two different
program images, one per fixture. Their [raw observations](audit/2026-12-03/minix68k-pilot/portable-independent-audit.json)
remain bound to that compiler.

The current harness uses the same fixture, target, driver and explicit flag
for a second compilation ending at readable EM (`-c.e`). At that point the
driver can reach `decode` directly after the C frontend, or pass through
`opt` first. Each of the four cells records the stage trace and intermediate
file as well as the actual MINIX program's exit and output. The [independent Linux replay](https://github.com/CrispStrobe/ack/blob/67bcc144686358c2b317243bf6f1a488240da84d/doc/audit/2026-12-04/minix68k-driver-selection/README.md#hosted-linux-compiler-and-guest-replay-at-52a30d27)
at `52a30d27` reproduced the original audit byte for byte. Readable EM for
`hello` measured 188 bytes at `-O0` and 157 at `-O1`. For `integers` the sizes
were 1,159 and 925. Four additional verbose full links confirmed that the MINIX
native backend received optimized EM at both settings. Each fixture produced
identical linked bytes and instruction counts across the two settings.

The preceding [DOS386 delivery](WASM-DOS386-MATRIX-2026-12-03.md) completed
at `ea20570b4`. The [delivery receipt](audit/2026-12-03/dos386-matrix/delivery-review/completed-delivery.json)
identifies the reviewed tree and both remote refs.

## Scope and unchanged inputs

This is the four-cell pilot selected by the
[remaining execution plan](WASM-REMAINING-EXECUTION-PLAN.md): the existing C
`hello` and `integers` programs, each at `-O0` and `-O1`. It runs their original
MINIX executables on a separately named native 68000 application runner.
The existing compiler, target runtime and fixture expectations are unchanged.

| Fixture | Exact expected stdout |
| --- | --- |
| `hello`, both optimization levels | `ACK wasm C/CPM\n` |
| `integers`, both optimization levels | `CP/M sum=21 factorial=720 wrap=0\n` |

The historical CP/M wording is intentional. The harness imports the canonical
fixture constructor, including its existing unsigned-short adaptation, and
checks its expected text against independent literal byte strings. It does
not import the runner's result evaluator or replace the fixtures with easier
programs. A successful pilot does not promote the full 28-cell MINIX matrix;
the full hosted matrix continues to report 460 checked executions and 132
explicit exclusions per host until a separate complete-target qualification.

## Executable and startup contract

The [loader](../plat/minix68k/emu/runner.c) reads the actual
[converter](../plat/minix68k/cv/cv.c) output: eight big-endian 32-bit header
words, magic `0x04100301`, text/ROM followed by initialized data, BSS and the
declared allocation. Its bounded GEMDOS-style relocation decoder rejects
truncation, invalid offsets, incomplete extensions, unsupported header fields
and unexpected trailing bytes. The default load base is `0x10000`; controls
also execute unchanged programs at `0x30000` to exercise real absolute-pointer
relocation. The runner does not translate the executable into Linux ELF.

The converter's first header byte is `0x04`, while the historical
`include/a.out.h` defines an `A_M68K` value of `0x0b`. This pilot deliberately
implements the converter's tested byte format; it does not silently rewrite
the image or claim compatibility with every historical MINIX loader format.

Initial memory and the argument/environment vectors follow the selected
[boot.s](../plat/minix68k/boot.s), including its long initial argument count
and subsequent 16-bit-word/32-bit-pointer stack adaptation. The alternative
historical `libsys/head_em.s` is not substituted. The CPU executes real guest
instructions; reset vectors and the trap-return page are exposed only in the
corresponding CPU phases, rather than as generally readable guest memory.

## Minimal application ABI

The supported trap is the target's `trap #0` synchronous BOTH message request.
Message fields use the real 2-byte integer/4-byte pointer layout and target
byte order, independently of host C struct alignment.

| Destination and operation | Implemented behavior |
| --- | --- |
| FS, WRITE | Exact bytes to descriptors 1 and 2, checked buffers and a shared output budget |
| MM, BRK | Bounded heap movement, zeroed growth and the target's ENOMEM reply when the reservation cannot fit |
| MM, EXIT | Actual signed guest status retained separately from the host process result |

SEND/RECEIVE, other messages, other descriptors and unsupported traps fail
explicitly. The runner does not provide a complete MINIX operating system,
process model, filesystem or device emulation. Every memory access checks the
complete span and alignment. Instruction and output limits are configurable;
the harness adds a wall-clock bound and process-group cleanup. A stopped CPU
without an EXIT message is an error.

Guest stdout and stderr remain raw separate byte streams. A JSON result records
the guest status, instruction count, output counts, loader configuration and
any explicit runner error. Host exit zero alone cannot qualify an application:
the independent harness also requires a real guest EXIT of zero, the exact
expected stdout and empty stderr.

## Independent controls and provenance

The [pilot harness](../scripts/test-minix68k-pilot.py) includes actual compiled
guest controls for nonzero exit, wrong output, stderr, unsupported calls,
invalid memory and loops. Independently assembled raw images challenge
header/relocation validation, unsupported traps/IPC, STOP, complete-span memory
checks and reserved-vector isolation. Positive controls run at two nonzero
load addresses. Output exhaustion is checked separately from guest success.

Compiler provenance, runner provenance and harness provenance remain separate.
The actual compiler installation must match its recorded file inventory.
When a runner build receipt is supplied, its binary, clean revision, unique
source inventory and every current selected source byte/mode must match.
This prevents an older runner executable from receiving a newer source label.
The closing build/test wrapper always supplies that receipt and verifies that
source did not change across building and qualification.

During development, the first trial used an older manual runner and reached
the 30-second bound on the actual STOP control after four C cases and 24
controls had passed. A rebuilt runner passed four C cases and all 29 controls.
That first observation remains a failed development trial. These exploratory
results remain separate from the clean-source qualification below.

## Clean local qualification and retained evidence

The [build/test receipt](audit/2026-12-03/minix68k-pilot/local-de76f10e/qualification-summary.json)
records a clean 9,632-entry runner/harness source inventory at `de76f10e`,
SHA-256 `c6a7fcecf1ca0e0f6580af81c87e7f8d96b85277d52264a81b5c932d63889296`.
The declared AB/Ninja rule built a fresh native runner; the gate verified
unchanged source across building, retaining the compiler and running the pilot.

The local native compiler is the separately authenticated Linux CI package
from source `51c3e61b`, run `47036603042`, artifact `15687435567`. Its original
source inventory has 9,530 entries. All 770 extracted compiler files and modes
were checked against that package and then retained for portable verification.
This local gate does not relabel the earlier package as a new compiler build.
The remote gate instead builds the native compiler from the new source.

| Local gate | Observed result |
| --- | --- |
| Existing C matrix cells | Four checked compilations/executions; exact stdout, empty stderr and guest exit zero |
| Guest, loader and oracle controls | 29 passed; 33 total raw execution observations including the four C cells |
| Process cleanup | Old kill-only cleanup demonstrably leaked descendants and late writes; current cleanup stopped both descendants and stabilized the evidence |
| Independent retained-byte audit | 9,632 runner/harness source entries, 9,530 compiler source entries, 770 compiler files/modes, all 33 raw executions and 52 command records verified |
| Auditor controls | Original evidence accepted; six altered variants rejected, including nonzero guest status with host exit zero and repaired hashes |
| Portable replay | All five archive parts, 375 files, 39,587,380 raw bytes and permission modes verified; independent audit passed again after extraction |

The [audit and reproduction guide](audit/2026-12-03/minix68k-pilot/README.md)
links the original audit, explicit rejection controls and relocated replay.
The complete local evidence archive is 19,586,256 bytes, SHA-256
`40f6661cd938e6056bac040f87066e54a8181080b1896c14aa454a670cd8fa0c`.
It includes the original raw compiler staging archive, compiled runner,
generated sources, build commands, receipts and guest observations. It has its
own identity, separate from the original native package or an Actions ZIP.

The [failed development trial](audit/2026-12-03/minix68k-pilot/development/first-stop-timeout.json)
retains its four passing C cases and 24 completed controls before the STOP
timeout. Its raw observations are not promoted to final qualification. The
later source/binary binding prevents that old-runner/new-source mismatch from
passing the final gate.

## Build and reproduction

The native runner has an optional declared build target:

```sh
make plat/minix68k+pilot-emu
```

It is not a dependency of the target's `all` export and is not included in
compiler or application packages. The source-bound qualification wrapper
builds the declared AB/Ninja rule in a fresh directory, records its commands
and binary identity, then runs the independent pilot:

```sh
python3 scripts/check-minix68k-pilot.py \
  --staging .obj/staging --output .obj/minix68k-pilot-clean
```

The checkout must be clean and the output directory must be new. Without an
external compiler receipt, the wrapper runs the ordinary native compiler build
and binds the staging inventory to that source. An explicitly supplied
`--compiler-receipt` instead preserves an independently authenticated compiler
package's original revision; it does not relabel it as a new compiler build.
Linux CI runs this gate and retains its evidence even on failure.

## Dependency notices and limits

The optional native test executable reuses the existing vendored Musashi core
and generator without modification. The core carries its own MIT permission;
the existing build also compiles SoftFloat Release 2b, which has a separate
upstream notice. The entire dependency closure is not described as MIT-only.
Both notices and their source identities remain part of the recorded inputs.

This pilot adds no browser-side MINIX execution, full hosted MINIX matrix,
other-language execution, physical hardware, mobile/webview or cross-host
reproducibility claim. Only after the bounded pilot is delivered should the
unchanged 28-cell target matrix be expanded and qualified with its own complete
native/Node/browser comparisons, runtime controls and retained-byte audit.
