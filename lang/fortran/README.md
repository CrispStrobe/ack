# Restored Fortran route

ACK builds the bundled AT&T/Bellcore f2c frontend and both historical runtime
libraries through the modern build system. A `.f` input is translated to C,
then goes through the same C frontend, EM optimizers, machine backend and
linker as other ACK programs. This produces the platform's final executable
format; generated C alone is not the supported delivery endpoint.

```sh
ack -mlinux386 -O1 -Iproject/include main.f functions.f -o program
```

The frontend is the historical fixed-form Fortran 77 translator, with its
existing extensions. It is not a modern free-form Fortran implementation.
Statements normally begin in column 7, labels occupy columns 1–5, and column
6 marks continuation. `INCLUDE` first tries the requested name and then the
ordered `ack -I...` directories. The driver's private `-J...` f2c option keeps
those directories separate from f2c's historical `-I2`/`-I4` type switches.
Each f2c invocation accepts one translation; the ACK driver handles a project
containing multiple `.f` files. It does not launch child processes.

The installed translator is `lib/ack/f2c`, its generated-code header is
`share/ack/include/ansi/f2c.h`, and each target has `libfortran.a`. The archive
contains individually selectable members from libF77 and libI77. Native
installations preserve all three original `Notice` files under
`share/ack/doc/fortran/`. The old replacement allocator is deliberately
excluded from the build. Host temporary files use ACK's checked exclusive
creation helper and are removed on success and handled failures.

## ABI and scope

Default `INTEGER`, `LOGICAL`, character lengths and the I/O control integers
use the target's 32-bit C `long`; `INTEGER*2` uses its 16-bit `short`. `REAL`
and `DOUBLE PRECISION` use target C `float` and `double`. The frontend's layout
model assumes four-byte REAL and eight-byte DOUBLE PRECISION. Targets without
working floating-point operations, or with another double representation,
must be qualified separately for the integer/character subset. A successful
integer fixture does not establish a floating-point contract.

Default decimal integer constants range from `-2147483648` to `2147483647`.
The extra magnitude `2147483648` is valid only with unary minus. For
example, `I=-2147483648` is valid, while `I=1-2147483648` contains an
out-of-range positive operand. Exponentiation binds before unary minus.
Use parentheses to raise a negative value to a power.

Statement label references must be in the range 1 through 99999. This
applies to branch targets, `ASSIGN`, loop terminators and labels in I/O
statements. A reference to label zero is an error.

Binary, octal and hexadecimal constants are 32-bit signed integer bit
patterns. For example, `B'1111'` is 15, `O'37777777777'` and `Z'FFFFFFFF'`
are both −1, and `Z'80000000'/2` folds to −1073741824. Leading zeros are
allowed. The translator rejects empty patterns and values that need more
than 32 significant bits.

The runtime is initialized when I/O is first used. Arithmetic-only programs
do not link its 100-entry unit table. Normal return, `STOP`, `PAUSE` exit and
signal termination invoke an optional cleanup callback; once I/O starts,
the callback and `atexit` registration preserve file finalization. The native
i51 platforms have no OS signals, so they use the platform's existing trap
path instead of initializing the Unix signal dispatcher.

`STOP` retains the historical runtime behavior: a nonempty stop code is
printed to the error channel and the program exits with status zero. Tests
therefore check the diagnostic as well as status. Fixed STOP/signal text uses
direct writes and does not allocate formatted-I/O buffers.

There are explicit platform restrictions:

* The full formatted-I/O image does not fit STC89, STC15W or z80bench's output
  capacity. Their useful route is the separately tested integer subset.
  The STC12/STC15 images also require actual RAM/stack execution checks;
  successful flash conversion alone is insufficient.
* The CP/M console-output and internal-character fixtures execute, but the
  larger external-input fixture exhausts the address-space budget. With
  the initial restored runtime, the formatted-input program had 57,029
  file bytes and data/BSS extending to `0xfc89`; it timed out in the native
  CP/M emulator. External-input and large-program support are not qualified
  by the small console fixtures.
* Platforms without `stat` use readable-file checks and textual names. They
  cannot identify hard-link aliases or establish that an unreadable file
  does not exist.
* `STATUS='NEW'` uses exclusive creation on the Linux, MINIX and OS X
  profiles. Other profiles return an I/O error instead of risking truncation.
  Scratch files additionally require deletion support. CP/M, OS X, pc86,
  Raspberry Pi and z80bench currently lack a usable `unlink` entry in their
  installed system libraries; deletion and scratch operations report errors.
* The small EM runner supplies console descriptors. Its seek probe returns
  `ESPIPE` for those streams; it does not provide a general filesystem.

These are measured fixture profiles and explicit runtime capabilities, not a
claim of full language conformance or physical-board qualification. The
WebAssembly package's catalog and qualification report determine which
target/language pairs are exposed to its API.

## Repeatable tests

Check integer limits, signed folding and invalid label references with just
the translator.

```sh
python3 scripts/test-fortran-integers.py .obj/staging/lib/ack/f2c
```

`scripts/test-fortran-runtime.py` requires an execution runner for every
selected target, checks exact output, retains artifact hashes, and records
the identities of compiler/runtime inputs. It includes an independent
negative arithmetic control so an unexecuted self-check cannot pass silently.

```sh
python3 scripts/test-fortran-runtime.py --staging .obj/wasm/native/staging

python3 scripts/test-fortran-runtime.py --staging .obj/wasm/native/staging \
  --target cpm --cpm-emu .obj/wasm/native/plat/cpm/emu/+emu/emu \
  --target em22 --em-int .obj/wasm/native/staging/lib/ack/em_int \
  --target emvm --emvm .obj/wasm/native/util/emvm/+emvm/emvm

python3 scripts/test-fortran-runtime.py --staging .obj/wasm/native/staging \
  --target stc89 --target stc15w --target stc12 --target stc15 \
  --emu8051-run /path/to/emu8051-run
```

Every profile checks integer arithmetic, arrays, `INTEGER*2` conversion
and integer powers. CP/M also runs the character tests. The small EM
runner adds console input. Linux and the full EM interpreter (`em22`,
`em24`, `em44`) also check decimal and bit constants, list-directed
input, floating-point and complex arithmetic, and file operations including
exclusive creation, rewind, reopening, deletion and scratch-file cleanup.
The Wasm matrix separately compares hosted and native final artifacts and
records runner availability.
