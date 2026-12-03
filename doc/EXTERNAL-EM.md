# External EM ingress (EM44 contract)

ACK's lower pipeline — EM encoding, optimisation, code generation, assembly,
linking and the EM interpreter — can serve compilers that are not part of
ACK. Such a producer emits **readable EM** (`.e`) and lets ACK do the rest.
This document is the contract those producers (Cowgol's EM backend,
CrispBASIC's compact EM route) build against. Both have bounded native EM44
pilots; their exact integration/evidence boundaries and remaining complete
toolchain gates are tracked under [EM02](SHARED-TOOLCHAIN-ROADMAP.md#em02) and
[EM03](SHARED-TOOLCHAIN-ROADMAP.md#em03).

## Artifacts

| Artifact | Produced by | Meaning |
| --- | --- | --- |
| `.e` | the external producer, or `ack -c.e` | Human-readable EM assembly. |
| `.k` | `ack -c.k` (`em_encode`) | Compact binary encoding of one EM module. |
| `.m` | `ack -c.m` (`em_opt`) | Optimised compact EM. |
| EM load image | `ack -mem44` with a runtime | Linked EM44 image (`e.out` header, magic `0x0EAD`) for `em_int`. |
| Native executable | `ack -mlinux386` with a runtime | The same EM through the i386 code generator and linker. |

A `.k` module is not executable; it must be linked with a runtime.

## The model

Only **EM44** is qualified: word size 4, pointer size 4. Every readable module
must start with `mes 2,4,4`. ACK itself refuses a module without the header
(`EM code should start with mes 2`) and a module whose sizes do not match the
platform (`Inconsistent word size`). EM44 has no general 8-byte integer
arithmetic in the interpreter; producers must lower wider integers
themselves or refuse them.

EM44 modules may be built for these destinations:

| Destination | Executed by | Status |
| --- | --- | --- |
| `em44` | `lib/ack/em_int` (the full EM interpreter) | qualified by `tests/external-em` |
| `linux386` | Linux i386 (or `qemu-i386`) | qualified by `tests/external-em` |

Other 32-bit destinations may work but are not part of this contract until
they have their own execution checks. EM22/EM24 modules are separate models,
not reinterpretations of EM44.

## The runtime must be explicit

ACK's platform descriptors choose startup code and libraries from the
*source-language suffix*. An external `.e` file has none, so a plain
`ack -mem44 prog.e` links **without** the C startup: the program still runs,
but `main`'s return value is discarded and the process exits 0. The check
suite keeps this as a negative control.

The supported runtime is **`c`**: ACK's ANSI C startup and libc, selected with
the driver flag `-.c`. The producer then provides:

* an exported procedure `$main` using the C calling convention
  (`pro $main,N` ... `ret 4`); its result is the process exit status;
* calls to libc/libsys procedures with the C convention: arguments pushed
  last-first, `cal $name`, `asp <bytes>` to drop them, `lfr <size>` for the
  result (for example `$write`, `$read`, `$_exit`).

Inside its own module a producer is free to use any convention that EM
supports — for example a static workspace with procedures that take no EM
parameters (as Cowgol does) — as long as calls *into* the runtime follow the
C convention above. Names without `$`/`.` prefixes must not collide with
libc symbols; declare module-private data with `ina`.

`scripts/external-em.py` enforces the contract:

```sh
python3 scripts/external-em.py --ack .obj/staging/bin/ack \
    --model em44 --runtime c [--target linux386] [-O] -o prog.out prog.e
```

It refuses an unknown model, a missing or unknown runtime, an unqualified
target, a non-EM input and a header that does not match the model, then
validates the EM44 load image header.

## Qualification

`tests/external-em/check.py` contains unit checks of the driver and live
checks with a language-neutral fixture, `program.e`. The fixture uses a
static workspace with two output values, byte and halfword wrap-around,
signed division and remainder, procedure parameters, an indirect call via
`lpi`/`cai`, and an exit status of 42. The live checks require exact output
and status on the interpreter and on linux386 (each with and without `-O`),
deterministic `.k` encoding, execution of the encoded module, and the
negative controls above. CI runs it in the Linux job of `ccpp.yml`.

```sh
make +compiler +em-interpreter
python3 tests/external-em/check.py --staging .obj/staging \
    --runner "$(command -v qemu-i386)" --output .obj/external-em
```

## In the browser (Wasm package)

The hosted compiler admits the same route with `language: 'em'` and explicit
`model: 'em44'` and `runtime: 'c'`, for the `em44` and `linux386` targets.
It refuses the same inputs as `scripts/external-em.py` before any worker
starts, plus `.k` input without the compact-EM magic and preprocessor
defines. Readable input runs through the packaged `em_encode` stage. The
public `createEmRunner()` (`em.mjs`) executes the resulting EM44 load image
in the packaged full EM interpreter; see [the Wasm guide](WASM.md#run-an-external-em-program).
`tests/wasm/external-em.mjs` requires the fixture's exact output and status
through the Wasm compiler and runner, byte equality with native ACK for both
targets at `-O0`/`-O1`, compact input, and timeout, cancellation,
output-limit and recovery controls in Node workers; CI runs it in the Wasm
workflow. A local Chromium check of the same compile/run/timeout/recovery
sequence passed, but browser engines are not yet part of that gate.

Not covered yet: EM22/EM24, other native targets, a browser-engine gate for
the EM runner, and mixed-language calls beyond the C runtime.


The contract above describes merged main at the 3 December 2026 intake.
Open [#137](https://github.com/CrispStrobe/ack/pull/137), head
`81d6fd9d375ec178a93694e0d91f6deb1306c9d4`, proposes a separate native EM22/
CP-M extension; do not treat it as browser EM22 or EM24 support. Merged #133
supplies the public EM44 path and #135 adds its Wasm publication gate. Current
source/release distinctions are recorded in [the plan](../PLAN.md) and
[release guide](RELEASING.md#desktop-delivery-checkpoint).

## Full interpreter and compact EMVM

These are different execution profiles and products. Their source is already
present; the next work packages and qualifies the full core consistently
across hosts rather than inventing another interpreter.

| Route | Current model and useful behavior | Boundary |
| --- | --- | --- |
| Native full `em_int` (`util/int`) | EM22/EM24/EM44 on supported POSIX builds; real language-runtime, file/clock/terminal, argument and diagnostic facilities. | Profile-dependent representations and services; native Windows full-runtime port and the six-cell release matrix are not yet qualified. |
| Full interpreter in Wasm | The existing packaged interpreter core is used by language/runtime qualification. Public `em.mjs` accepts linked EM44 images with a bounded console/argument/flat-file interface. | The public facade is not an EM22/24 promise and does not expose host directories or a general process API. No instruction budget or source-debug session protocol yet. |
| Compact `emvm_host` | Integer-only EM22, two-byte word/pointers, constrained memory, POSIX/Wasm file/clock/terminal adapter. | Separate capability and capacity contract; no floating or other pointer models. It is not the native Windows full interpreter. |
| Original compact UART/embedded `emvm` | Small interpreter core, including original host/embedded build routes and measured constrained fixtures. | Preserve device-specific memory budgets and service restrictions. A host test or a full-runtime desktop release does not qualify a physical MCU. |

The full route is already useful beyond minimal bytecode examples. Existing
[C I/O](../scripts/test-em-io-widths.py),
[Pascal pointer](../scripts/test-pascal-pointer-widths.py),
[Modula-2 I/O](../scripts/test-m2-io-widths.py),
[Fortran](../scripts/test-fortran-runtime.py),
[Occam](../scripts/test-occam-runtime.py) and
[Algol 68S](../scripts/test-a68-runtime.py) checks execute installed runtime
programs in their declared models. Six language profiles are cataloged on
EM22; Algol 68S additionally uses EM24/44 rather than EM22. These fixtures
establish their named behavior, not arbitrary POSIX or language conformance.

Use the full interpreter for deterministic language/runtime comparisons,
cross-language experiments, historical software, teaching and applications
whose measured performance and service requirements fit the profile. Measure
execution, startup/download and memory costs before selecting it for an
application. EM44's four-byte words/pointers and binary64 floating operations
do not provide general exact integer64 arithmetic: the current full core's
integer arithmetic/conversion paths and image initializers still require the
[W64-1 operation-by-stage work](SHARED-TOOLCHAIN-ROADMAP.md#w64-1).

## Planned shared full-runtime delivery

ACK owns this work under EM01/EM05 and SC01/SC02/SC04/SC06/SC07/SC08; language
consumers own their bindings and independent expected results. The
[desktop milestone](SHARED-TOOLCHAIN-ROADMAP.md#integrated-em44-and-desktop-delivery)
starts with EM44 and can ship before wide-address/native64 backends.

- [ ] Keep one maintained full-interpreter semantic core and version its
  image/model, runtime/host services and CLI/worker/debug interfaces separately.
  Define accepted legacy versions and explicit refusal of mixed profile,
  wrong runtime, malformed lengths, unsupported operations and stale assets.
- [ ] Build usable native and Wasm runner products with equivalent supported
  console/files/arguments/status/traps and observable bounds. Port native
  Windows services and qualify Apple Silicon, Linux AArch64 and the other
  desktop cells; a compiler-host build alone is insufficient. Preserve the
  compact EMVM's independent resource profile and refusal behavior.
- [ ] Add instruction-budget accounting, defined trap/location reporting and
  bounded host operations while retaining deadline/cancel termination. Prove
  exact boundary behavior, infinite-loop rejection, pending I/O cancellation,
  clean restart and no memory/file/session leakage.
- [ ] Adapt existing `fil`/`lin`, trace/stop/dump and i51 source metadata into
  SC06's versioned breakpoint/step/frame/value protocol. Begin with unoptimized
  EM44 in native and Wasm sessions; reject stale maps and unavailable values,
  and serialize wide values exactly when W64-1 enables them.
- [ ] Qualify the actual Cowgol 8/16/32-bit and compact CrispBASIC producer
  pipelines in CLI, Node and Chromium/Firefox/WebKit. Include all compiler,
  encoder/optimizer/linker and runtime assets in verified offline packages;
  preserve their independent arithmetic/error/ownership oracles.
- [ ] Publish source-bound standalone runner, SDK and named application
  releases with fresh-machine execution, relocation and signing/verification
  evidence for every advertised host. Use [the release gates](RELEASING.md#planned-desktop-release-qualification).

Exact64 values and helpers (W64-1/W64-4), 64-bit word/pointer/address models
with versioned images (W64-2), and native Linux/macOS/Windows ISA/ABI outputs
(W64-3/EM06) remain separate projects. Eight-byte constants surviving an
encoder, or a full interpreter running on a 64-bit OS, closes none of those
operation/model/backend gates.
