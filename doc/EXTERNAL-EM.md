# External EM ingress (EM44 and EM22 contract)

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
| EM load image | `ack -mem44`/`-mem22` with a runtime | Linked EM image (`e.out` header, magic `0x0EAD`) for `em_int`. |
| Native executable | `ack -mlinux386`/`-mcpm` with a runtime | The same EM through a native code generator and linker. |

A `.k` module is not executable; it must be linked with a runtime.

## The models

Two models are qualified, each with its own module header:

| Model | Word | Pointer | Header |
| --- | --- | --- | --- |
| `em44` | 4 | 4 | `mes 2,4,4` |
| `em22` | 2 | 2 | `mes 2,2,2` |

Every readable module must start with its model's header. ACK itself
refuses a module without one (`EM code should start with mes 2`) and a module
whose sizes do not match the platform (`Inconsistent word size`). Neither
model has general 8-byte integer arithmetic in the interpreter; producers
must lower wider integers themselves or refuse them. In EM22, 4-byte integers
are two-word values: use the double-word forms (`ldc`, `lde`/`sde`,
`ldl`/`sdl`, `loi 4`/`sti 4`, `adu 4`, `cmi 4`/`cmu 4`, `dvi 4` and so on)
and `cii`/`cuu` to convert between one and two words.

Modules may be built for these destinations:

| Model | Destination | Executed by | Exit status | `\n` on the console |
| --- | --- | --- | --- | --- |
| `em44` | `em44` | `lib/ack/em_int` (the full EM interpreter) | main's result | LF |
| `em44` | `linux386` | Linux i386 (or `qemu-i386`) | main's result | LF |
| `em22` | `em22` | `lib/ack/em_int` | main's result | LF |
| `em22` | `cpm` | an 8080 CP/M system (ACK's `plat/cpm/emu` in the checks) | **not available** | CR LF |
| `em22` | `pc86` | a PC booting the 8086 floppy image (ACK's `plat/pc86/emu` in the checks) | **not available** | LF CR |

CP/M has no process exit status: ACK's CP/M startup returns to the command
processor, so main's result is not observable there. ACK's CP/M library also
writes each `\n` to the console as CR LF. A `pc86` program is a bare boot
image: the console shows `ACKBOOT`, one dot per loaded sector and `Running.`,
then the program's output with each `\n` written as LF CR, and after main
returns `Halted.` before a terminal loop. The checks require that exact frame
and stop the emulator at the halt marker; an 8086 fault such as a divide
overflow ends the emulator with an error before it. Producers that need a
result on CP/M or `pc86` must print it.

Other destinations may work but are not part of this contract until they
have their own execution checks. The models are separate: an EM44 module is
never reinterpreted as EM22 or the reverse, and EM24 is not qualified.

## The runtime must be explicit

ACK's platform descriptors choose startup code and libraries from the
*source-language suffix*. An external `.e` file has none, so a plain
`ack -mem44 prog.e` links **without** the C startup: the program still runs,
but `main`'s return value is discarded and the process exits 0. The check
suite keeps this as a negative control.

The supported runtime is **`c`**: ACK's ANSI C startup and libc, selected with
the driver flag `-.c`. The producer then provides:

* an exported procedure `$main` using the C calling convention
  (`pro $main,N` ... `ret <word>`); its result is the process exit status
  where the destination has one;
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
python3 scripts/external-em.py --ack .obj/staging/bin/ack \
    --model em22 --runtime c [--target cpm|pc86] [-O] -o prog.out prog.e
```

It refuses an unknown model, a missing or unknown runtime, an unqualified
target, a non-EM input and a header that does not match the model, then
validates the EM44 load image header.

## Qualification

`tests/external-em/check.py` contains unit checks of the driver and live
checks with two language-neutral fixtures. `program.e` (EM44) uses a static
workspace with two output values, byte and halfword wrap-around, signed
division and remainder, procedure parameters, an indirect call via
`lpi`/`cai`, and an exit status of 42. `program22.e` (EM22) covers the same
ground at 2-byte words and adds two-word (32-bit) addition, subtraction,
unsigned decimal conversion and signed division and remainder. The live
checks require exact output on every destination (each with and without
`-O`; framed console output on `pc86`) and status 42 where the destination has one, deterministic `.k`
encoding and execution of the encoded module for both models, and the
negative controls above, including an EM44 module refused by `em22`. CI runs
it in the Linux job of `ccpp.yml`.

The staging tree needs the `em44`, `linux386`, `em22` and `cpm` platforms
plus `pc86` for the boot-image destination (the default `PLATS = all` has
them) and the CP/M and pc86 emulators:

```sh
make +compiler +em-interpreter plat/cpm/emu/+emu plat/pc86/emu/+emu
python3 tests/external-em/check.py --staging .obj/staging \
    --runner "$(command -v qemu-i386)" --cpm-emu .obj/plat/cpm/emu/+emu/emu \
    --pc86-emu .obj/plat/pc86/emu/+emu/emu --output .obj/external-em
```

## In the browser (Wasm package)

The hosted compiler accepts `language: 'em'`, `runtime: 'c'` and an explicit
model. EM22 can target `em22` or `cpm`, and EM44 can target `em44` or
`linux386`. A package advertises its available targets per model.
It refuses the same inputs as `scripts/external-em.py` before any worker
starts, plus `.k` input without the compact-EM magic and preprocessor
defines. Readable input runs through the packaged `em_encode` stage. The
public `createEmRunner()` (`em.mjs`) executes EM22 and EM44 load images in the
full EM interpreter. Use `createCpmRunner()` for the CP/M `.COM` output. See
[the Wasm guide](WASM.md#run-an-external-em-program).
`tests/wasm/external-em.mjs` checks the fixtures' exact output and status
through the Wasm compiler and runners, byte equality with native ACK for all
four targets at `-O0`/`-O1`, compact input, and timeout, cancellation,
output-limit, instruction-limit (`instructionLimit`, `INSTRUCTION_LIMIT`)
and recovery controls in Node workers. CI includes those checks in the Wasm
release workflow. A local Chromium check covered EM44 compile, run, timeout,
and recovery.

The browser route does not offer `pc86`; it is a native destination only.

Not covered yet: EM24, other native targets (including `msdos86`), `pc86`
in the browser, a browser-engine gate for the EM runner, and mixed-language
calls beyond the C runtime.
