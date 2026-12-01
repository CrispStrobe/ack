# Occam on pc86, z80bench and PDP V7 — 2026-12-01

## Qualified profiles

| Target | Implemented behavior | Evidence | Explicit limits |
| --- | --- | --- | --- |
| `pc86` | Cooperative process channels; BIOS keyboard readiness and character input; RAW/TEXT console I/O | 30 Occam executions and six direct C BIOS/descriptor controls, O0/O1 | No disk file service or advancing clock; no physical keyboard/terminal claim |
| `z80bench` | Cooperative process channels; immediate samples of the real port-0 input latch; byte output to the latch | 24 Occam executions and two direct C descriptor controls, O0/O1 | Input is a sampled latch, not a byte queue; no empty/EOF signal, files, terminal modes or advancing clock |
| `pdpv7` | Process channels and output; seekable regular-file input; real V7 terminal mode requests | 28 target links, 16 host adapter contract checks and one rejected byte oracle | Device/console/pipe input fails explicitly before reading; no PDP CPU or V7 OS execution in this receipt |

The normal target builds export their Occam runtime archives and headers.
These are component qualifications; they do not establish that the combined
WebAssembly package has been rebuilt and tested with these changes.

## pc86: actual BIOS polling

`adapters/pc86.s` checks BIOS INT 16h/AH=1 and consumes a character with AH=0
only when ZF indicates that one is ready. This is the documented BIOS keyboard
contract, not an always-ready substitute. See the Phoenix
[System BIOS reference, Return Keyboard Status](https://bitsavers.org/pdf/ibm/pc/ps2/bios/System_BIOS_for_IBM_PC_XT_AT_Computers_and_Compatibles_198908.pdf#page=172).
The C adapter distinguishes no input from a ready NUL, preserves unsigned byte
values, implements the BSP's existing text echo/newline behavior and bypasses
text translation for RAW output.

The native pc86 emulator previously implemented only display, disk and serial
interrupts. Its new INT 16h implementation retains the pending character across
status calls, consumes it on AH=0, maps the host newline to a BIOS carriage
return, and sets the actual BIOS zero flag. A closed empty pipe never becomes a
fake NUL key. Blocking reads wait through host nonblocking descriptors without
changing their flags.

The runtime controls cover integer extremes, byte arrays/stores, PAR channels,
bounds and deadlock diagnostics, binary NUL/255 input, RAW LF versus TEXT LF/CR,
wrong byte rejection, unavailable files and explicit `NOW` failure. Empty-input
ALT and delayed external input pass with blocking and nonblocking host
descriptors. Four additional C executions exercise the existing `read()` path
through BIOS AH=0 independently of the new Occam status wrapper.

The generic language gate exposed a separate pc86 descriptor bug: `close()`
returned EBADF for every descriptor, so all four Pascal cells printed their
correct result and then failed with `file OUTPUT: close error`. The repaired
BSP tracks its three real console handles. Closing an open handle retires it;
duplicate close, closed-handle read/write and closed-handle `isatty` reject it.
Closing one handle leaves the other BIOS console handles usable. Two C controls
check this lifecycle and require their final marker from the surviving stderr
handle. The before/after generic receipts retain the original failure.

pc86 startup prints `Running.` and eventually `Halted.`, then enters its existing
terminal loop. The gate requires that complete transition and exact intervening
bytes, then terminates the host emulator. It does not interpret the termination
signal as a guest exit status. The largest qualified image is 20,696 bytes;
this is an observed fixture size, not a proof of arbitrary-program capacity in
the BSP's single 64 KiB code/data/stack segment.

## z80bench: a sampled port, with explicit boundaries

The board contract defines an input latch at port 0. `_sys_rawread()` executes
the real `IN 0` instruction; each Occam input therefore samples the current
latch value immediately. There is no queue-ready bit, and the adapter does not
invent one. The gate supplies latch value 90 and requires two matching samples;
supplying 91 must produce the independent rejection marker. An ALT input guard
is eligible whenever it samples this port; a stream-oriented empty-input test
would describe different hardware and is not used.

Core arithmetic, byte operations, PAR/channels and negative trap controls all
execute on the real CPU emulator with its 32 KiB ROM/RAM mapping. The largest
qualified image is 19,013 bytes. The adapter explicitly rejects terminal mode
requests. `NOW` explicitly reports the unavailable clock instead of accepting
the existing C `time()` zero placeholder. The normal no-file service remains
an error. No terminal, file, timer or input-EOF support is inferred from these
executions.

The port BSP now tracks descriptor closure too. Its previous `close()` accepted
a descriptor without retiring it, and `isatty()` reported a terminal for any
number. The new descriptor controls check a real latch sample, descriptor
retirement, closed-handle failures and independent output through the surviving
stderr handle. Open latch handles report ENOTTY; invalid or closed handles
report EBADF. Stdio buffering therefore follows the actual nonterminal profile.

### Legacy C APIs outside these profiles

The pre-existing pc86 and z80bench C `time()` implementations still return a
constant zero, and their `signal()` implementations return SIG_DFL without
installing a handler. These are unsupported legacy placeholders, not qualified
clock or signal services. The Occam routes reject `NOW` explicitly and do not
use those placeholders as timers. This scoped restoration does not establish
POSIX process, signal or full operating-system conformance.

## PDP V7: regular files without blocking stream input

The audit measured concrete missing primitives: a direct `fcntl` call fails to
link with undefined `_fcntl`; `select` fails with undefined `_select`; and
the current `stty` wrapper fails with undefined `__ioctl`. `gtty` does link.
The installed copied `select.h` declaration consequently provides no usable
readiness implementation. These failed probe commands are retained.

The new adapter uses the existing real `fstat`, `lseek` and `ioctl` services.
It checks the V7 file-mode field, then requires a successful nonmutating
`lseek(fd, 0L, 1)` before `getc`. Both checks matter: the
[V7 lseek manual](https://www.tuhs.org/cgi-bin/utree.pl?file=V7/usr/man/man2/lseek.2)
states that character-device seeking does nothing and pipe seeking fails.
The [V7 stat layout](https://www.tuhs.org/cgi-bin/utree.pl?file=V7/usr/include/sys/stat.h)
defines the mode field and 30-byte PDP record. The adapter uses a 15-word
buffer, avoiding assumptions about the compiler host's structure padding.
Unsupported input reports a specific diagnostic before any byte read can
suspend the cooperative scheduler. Regular files retain real byte/EOF/error
behavior. Disk operations can incur normal storage latency.

Mode requests use V7 `TIOCGETP`/`TIOCSETP` directly, with the six-byte record,
RAW, ECHO and CRMOD flags documented in
[V7 sgtty.h](https://www.tuhs.org/cgi-bin/utree.pl?file=V7/usr/include/sgtty.h).
Unrelated terminal fields are preserved. Ordinary files returning ENOTTY need
no terminal change. This avoids depending on the defective `stty` wrapper and
does not manufacture a POSIX `fcntl` service.

The host contract includes NUL, 255, EOF, I/O errors, character/block devices,
directories, unknown file types, a pipe reported with regular inode mode,
invalid descriptors, mode preservation and ioctl failures. Rejected inputs
must make no `getc` call. A deliberately wrong byte expectation must emit its
specific rejection and exit 91. These syscall observations test the actual
adapter source but are not an emulated V7 kernel. The 28 complete target images
range from 19,074 to 28,296 bytes; process scheduling and files on a real V7
system remain unexecuted in this component receipt.

## Evidence and reproduction

Deterministically compressed receipts are in
`doc/audit/2026-12-01/occam-bare-v7/`. `index.json` lists their compressed and
uncompressed SHA-256 digests. The bare receipt records 62 exact executions; the
PDP contract receipt points to the complete 28-link inventory and records host
positive/negative commands. The primitive audit retains its failed probes.

The generic native receipt exercises the runner path in
`scripts/test-wasm-targets.py`: two maintained fixtures for each of C, Pascal,
Modula-2, BASIC, Fortran and Occam on both pc86 and z80bench, at O0/O1. All 48
normal cells compile and execute with their exact expected result. z80bench
Fortran uses the existing integer profile; each of its two fixtures also has a
deliberately wrong arithmetic expectation at O0/O1. All four wrong-oracle cells
emit the exact `STOP 1 statement executed` diagnostic. This gives 52/52 final
generic executions. `generic-inputs.json.gz` preserves the exact source inputs,
profiles, derivations and cell selection.

The initial generic receipt records 52 successful compilations, 48 passing
executions and the four pc86 Pascal close failures. The final gate retains the
same output oracles; it does not normalize away the diagnostic. For no-output
fixtures, the bare runners report `not-run` unless an independent failure
diagnostic has been qualified. Neither board supplies a guest exit code to these
emulators. The pc86 runner requires the complete boot terminal-loop transition
and strips only its measured envelope; the z80bench runner uses latch value zero
and a 100,000,000-instruction bound. Only pc86's real LF/CR convention is
normalized. The focused RAW controls remain byte-exact.

The recorded checkout is `8f173afecb434760ba02de6788d02132a54f20b4` with concurrent
source edits. Installed compiler/runtime inventories, emulator hashes, relevant
source hashes and final artifacts are included. These are isolated installed
component stages, not clean builds identified solely by that revision. Later
shared-runtime changes must run these gates again as part of package validation.

```sh
python3 scripts/test-occam-bare-platforms.py \
  --staging /absolute/path/to/installed/ack \
  --pc86-emulator /absolute/path/to/pc86-emu \
  --z80bench-emulator /absolute/path/to/z80bench-emu \
  --output /absolute/path/to/fresh/bare-results

python3 scripts/test-occam-pdpv7.py \
  --staging /absolute/path/to/installed/ack \
  --output /absolute/path/to/fresh/v7-results
```

The full hosted matrix accepts optional `--pc86-emu` and `--z80-emu` paths.
Supplying either requires that executable; omitting it preserves an explicit
unavailable-runner result. `scripts/build-wasm.py` builds the pc86 BIOS emulator
when pc86 is selected, as it already does for the z80bench emulator. The saved
generic receipt here uses the native portion of that harness, so it records no
WebAssembly/native byte comparison and makes no hosted-compilation claim.
