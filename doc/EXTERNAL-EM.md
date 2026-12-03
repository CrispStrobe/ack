# External EM ingress (EM44 contract)

ACK's lower pipeline — EM encoding, optimisation, code generation, assembly,
linking and the EM interpreter — can serve compilers that are not part of
ACK. Such a producer emits **readable EM** (`.e`) and lets ACK do the rest.
This document is the contract those producers (Cowgol's EM backend,
CrispBASIC's compact EM route) build against.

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
output-limit, instruction-limit (`instructionLimit`, `INSTRUCTION_LIMIT`)
and recovery controls in Node workers; CI runs it in the Wasm
workflow. A local Chromium check of the same compile/run/timeout/recovery
sequence passed, but browser engines are not yet part of that gate.

Not covered yet: EM22/EM24, other native targets, a browser-engine gate for
the EM runner, and mixed-language calls beyond the C runtime.
