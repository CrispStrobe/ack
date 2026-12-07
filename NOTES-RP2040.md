# NOTES — plat/rp2040 (RP2040 / Raspberry Pi Pico)

Branch `feat/rp2040-platform`.  Every command below was run in
`/Users/christianstrobele/code/local/ack-rp2040` unless another directory is
named, and the outputs are copied from the terminal.

## 0. Build

The task's build line says `PLATS = em44 linuxarm cpm`; this tree has no
`plat/linuxarm` (the 64-bit ARM host platform is not in it), so the platform
list used is the one NOTES-THUMB.md used:

    mkdir -p .obj/nat/tmp
    sed 's/^PLATS = all$/PLATS = em44 linuxppc cpm/' Makefile > .obj/nat/Makefile
    TMPDIR=$PWD/.obj/nat/tmp PYTHONPATH=/Users/christianstrobele/code/local/ack/.obj/python-deps \
      gmake -f .obj/nat/Makefile OBJ=.obj/nat PREFIX=$PWD/.obj/nat/staging LUA=lua \
      NINJA='ninja -j3' AB_SANDBOX=no +compiler

    rc=0   (4690 ninja steps, last: EXPORT util/int/+all/.obj/nat/staging/lib/ack/em_int)

with `rp2040` added once the platform exists:

    sed 's/^PLATS = all$/PLATS = em44 linuxppc cpm rp2040/' Makefile > .obj/nat/Makefile
    ... gmake ... plat/rp2040/+all

    [9/14] ACKCC plat/rp2040/+boot
    [10/14] EXPORT plat/rp2040/+all/.obj/nat/staging/share/ack/rp2040/boot.o
    [11/14] ACKLIB mach/thumb/libem/+lib_rp2040_lib
    [12/14] ACKLIB mach/thumb/libend/+lib_rp2040_lib
    [13/14] EXPORT plat/rp2040/+all/.obj/nat/staging/share/ack/rp2040/libem.a
    [14/14] EXPORT plat/rp2040/+all/.obj/nat/staging/share/ack/rp2040/libend.a

## 1. M1 — the boot path, and which runner needs what

Two facts about the runners decided the design; both are quoted from the
sources in `~/code/local/bw-board-master` @ `d57c8e79`:

* `src/rp2040js-adapter.js`, `bootFromFlash()`:

      entryPC = FLASH_BASE;   // stage 2 first, what real silicon does
      entrySP = BOOT_SP;

  so rp2040js starts at flash+0 and **executes** whatever is there.
* `src/labwired-catalog.js`, the rp2040 descriptor:

      # The RP2040 bootrom runs a 256-byte second-stage bootloader (boot2) from the
      # top of flash; the application vector table follows it at flash_base + 0x100.
      # LabWired does not execute boot2 (flash is directly mapped), so it relocates
      # the reset vector past the stage-2 blob using this offset.
      reset_vector_offset: 0x100

  so labwired starts at flash+0x100 and never runs boot2, but it *reads* the
  vector table from flash+0x100.

The two therefore need different halves of the same real image, and a real
Pico needs both.  Decision: **option (a) with (b)'s layout** — a genuine
256-byte boot2 written in ACK assembly at flash+0x000, and the vector table
linked at flash+0x100.  Consequences:

* silicon and rp2040js run boot2 (SSI programming), then hand over to the
  vector table at +0x100;
* labwired skips boot2 and finds the same vector table at +0x100;
* the image is a real Pico image: boot2's header word is an SRAM stack
  pointer, word 1 is the Thumb entry, and the last word is the bootrom CRC32
  of the other 252 bytes.

`plat/rp2040/boot2.s` performs the W25Q080/W25Q16JV sequence of RP2040
datasheet section 4.10 in the same order as the pico-sdk second stage: QSPI pad
setup, SSI off / 4-cycle baud / 1-cycle sample delay / 8-bit frames, status
register 2 check and 01h write-enable + status write with WIP polling, the
0xEB dummy read with the 0xA0 mode bits, then the continuous-XIP
reconfiguration and a branch to 0x10000100 (or `bx lr` when called from RAM,
which is how the pico-sdk runtime re-runs it).  Only r0-r3 and the stack are
used, so the blob runs from the SRAM copy on silicon and from the flash window
in the emulators.

The checksum is written by `plat/rp2040/tools/boot2crc.py`, which reproduces
the ROM's "bass-ackward" CRC32 (the pico-sdk's `pad_checksum`): the reflected
CRC32 with the seed inverted, over byte-reversed input, bit-reversed.

    $AS -o boot2.o plat/rp2040/boot2.s
    $A/util/led/+led/led -o boot2.out boot2.o
    $A/util/amisc/+aout2bin/aout2bin boot2.out boot2.bin
    $ .obj/rp2040/boot2.raw: 236 bytes from 0x0
    python3 plat/rp2040/tools/boot2crc.py boot2.raw
    .obj/rp2040/boot2.raw: 256 bytes, checksum 0xd05fcfb8

Cross-check against the pico-sdk's own tool (fetched to /tmp for the check,
not used by the build): feeding the same 236 bytes to
`src/rp2040/boot_stage2/pad_checksum` produces a byte-identical 256-byte blob
- `official pad_checksum: 256 bytes; equal to ours: True crc b8cf5fd0`
(little-endian `d05fcfb8`).

## 2. M2 — UF2, Intel HEX and raw binary

New tools in `util/amisc`, sharing `aimage.c`:

    aout2uf2   .out -> UF2: 512-byte blocks, magic 0x0A324655/0x9E5D5157,
               end magic 0x0AB16F30, family flag 0x2000, family 0xe48bff56,
               256-byte payload windows and a zero-padded tail.
    aout2hex   .out -> Intel HEX: 16-byte type-00 records, type-04 extended
               linear address records, type-01 end record, two's-complement
               checksums.
    aout2bin   .out -> raw image (rewritten on aimage.c; same CLI as before).

All three take `-b <base>` (default 0x10000000), `-B <boot2>` and `-r`:

* `-B` places the 256-byte stage-2 blob at the image base and requires the
  first section to start at base+0x100 (it refuses a UF2 whose first words are
  not an SRAM SP and a Thumb reset vector);
* `-r` is the ROMable layout: `.text` and `.rom` execute in place, `.data`'s
  initial bytes go at the `endrom` symbol (which the linker places right after
  the code), and `.bss` is not written at all.  `plat/rp2040/boot.s` copies
  `endrom..+size` to `begdata..enddata` and clears `begbss..endbss`.

Verification, independent of the writer:

    $ .obj/rp2040/t/t.uf2: 1260 bytes from 0x10000000 in 5 UF2 blocks, family 0xe48bff56

decoded with microsoft/uf2's `utils/uf2conv.py` constants and block parser:

    uf2conv decode: 1280 bytes from 0x10000000 family 0xe48bff56
    uf2conv decoded 1280 bytes; aout2bin 1260 bytes; prefix equal: True tail zeros: True

(the 20 extra bytes are UF2's fixed 256-byte payload window), and

    picotool info -p t.uf2
    File t.uf2 family ID 'rp2040':
    Fixed Pin Information
     none

Intel HEX, decoded by binutils rather than by our reader:

    $ .obj/rp2040/t/t.hex: 1260 bytes from 0x10000000
    $ arm-none-eabi-objcopy -I ihex -O binary t.hex t.hex.bin
    $ cmp t.bin t.hex.bin && echo ...
    HEX round-trips to the same image (1260 bytes)

The tests also check the boot2 CRC of the linked image itself:

    PASS boot2      checksum ok, family 0xe48bff56
    PASS vectors    SP 0x20040000, reset 0x10000141
    PASS uf2        1329 bytes decode to the same image as aout2bin
    PASS hex        Intel HEX round-trips to the same image

## 3. M3 — plat/rp2040

    descr        flash 0x10000000, SRAM 0x20000000, 264 KiB;
                 -a0:4..-a3:4 -b0:0x10000100 -b2:0x20000000
                 (.text at flash+0x100, .rom after it, .data at the bottom of
                 SRAM, .bss after it); cv = aout2uf2 -b 0x10000000
                 -B .../boot2.bin -r, i.e. `ack -mrp2040 x.c -o x.uf2` writes
                 a UF2.
    boot.s       vector table (SP 0x20040000, reset vector with the Thumb bit
                 from .thumb_func), SP reload, VTOR = the table, .data copy,
                 .bss clear, console init, `bl _main`, `push {r0}`, `bl _exit`;
                 a fault trap stores 0xDEAD at 0x20041FFC.
    libsys/      UART0 PL011 at 0x40034000 on GP0: RESETS reset release,
                 CLK_PERI enable, IO_BANK0 FUNCSEL 2, 115200 8N1; _write,
                 _read (returns 0), _exit ("exit <status>\n", EOT, park).
    include/     ack/plat.h, ack/fcntl.h, ack/signal.h, sys/types.h
    mach/thumb/libend/  endrom/enddata/endbss/_end markers (new: the Thumb
                 backend had no libend, so no platform could link it).

Data model EM44, as everywhere else on 32-bit ACK targets.  `.data` is linked
in SRAM and its initial image rides behind the code in flash; the startup
copies it, so this is a flash-resident image, not a load-image trick.

Test suite (`tests/rp2040/run-tests.py`, which builds each program with
`cem -> mcg -> as -> led -> aout2uf2` and runs it):

    PASS c42          exit 42 on rp2040js + labwired
    PASS c48          exit 48 on rp2040js + labwired
    PASS fib          exit 55 on rp2040js + labwired
    PASS arrays       exit 90 on rp2040js + labwired
    PASS structs      exit 10 on rp2040js + labwired
    PASS initialised  exit 54 on rp2040js + labwired
    PASS switch       exit 7 on rp2040js + labwired
    PASS print        exit 5 on rp2040js + labwired
    PASS divmod       exit 146 on rp2040js + labwired
    PASS boot2        checksum ok, family 0xe48bff56
    PASS vectors      SP 0x20040000, reset 0x10000141
    PASS uf2          1329 bytes decode to the same image as aout2bin
    PASS hex          Intel HEX round-trips to the same image

    all checks passed

(`print` is a C program that calls `write(1, "AC", 2)` and returns 5; `divmod`
exercises `.dvu4`/`.dvi4`/modulo - 100/7*10 + 100%7*3 = 146.)

### The C library does not link (blocked, as the task anticipated)

`lang/cem/libcc.ansi` for rp2040 fails, so `libc.a`, `c-ansi.o`, `libpascal.a`
and `libmodula2.a` do not exist and the driver cannot link a C file:

    $ ack -mrp2040 d.c -o d.uf2
    .../staging/lib/ack/em_led: can't read .../share/ack/rp2040/c-ansi.o (fatal)

The first library failure is `printf`'s core:

    $ ack -mrp2040 -c doprnt.c -o doprnt.o
    .../lib/ack/rp2040/mcg: fatal: no register available for phi value
    .../bin/ack: .../mcg died with signal 6

and the first non-printf one is a branch-range failure in the maths library:

    [81/568] ACKCC lang/cem/libcc.ansi/+lib_rp2040/.../core/math/asin.c
    FAILED: ... asin.o
    "ack.ack-1e34aace.s", line 238: thumb: b: target out of range (+/-2046 bytes)

`plat/rp2040/build.py` therefore exports `boot.o`, `boot2.bin`, `libsys.a`,
`libem.a` and `libend.a` directly instead of calling `build_plat_libs()`, which
would demand the whole language-library set; `make plat/rp2040+all` is green
and the test suite links programs by hand.  Pascal and Modula-2 hello programs
are blocked by the same thing (their runtimes are part of the same library
set): no `libpascal.a`/`libmodula2.a` for rp2040 exists to link.

## 4. M4 — the runners

`plat/rp2040/tools/rp2040-run.mjs` (Node, no dependencies of its own) runs one
UF2 on both engines and compares them:

* **rp2040js** — bw-board's `src/rp2040js-adapter.js`, imported by path with a
  Node solve hook (`rp2040js-hooks.mjs`) that maps its bare `rp2040js` import
  to the copy installed for these tools.  The UF2 is decoded block by block
  and handed to the adapter's `bootFromFlash()`, so boot2 runs.
* **labwired-core** — the same UF2 converted with bw-board's `uf2ToElf()`
  (its UF2 reader and ELF writer), run by `labwired v0.26.0` with the rp2040
  chip descriptor taken from bw-board's `LABWIRED_CATALOG.rp2040.chipYaml`:
  `labwired run --chip <yaml> --firmware <elf> --max-steps N`.

Same image, two engines:

    [rp2040js] uart: "exit 42\\n"
    [rp2040js] exit: 42 (6440 instructions)
    [labwired] uart: "exit 42\\n"
    [labwired] exit: 42
    MATCH: 8 UART bytes and exit status 42 identical

Sizes and instruction counts (rp2040js, retired instructions, which is the
only timing figure either engine can be trusted for here - neither is
cycle-accurate, and labwired reports no count):

    program         .text+.rom+.data   image    instructions to EOT
    return 42       996+0+8            1260     6440

(`asize t.out` for the first: `996+0+8+0+0 = 1004 = 0x3ec`; the image adds the
256-byte boot2 and the 4-byte alignment padding.  The `write` test's image is
1329 bytes; its instruction count was not measured separately.)

`--dump <addr>:<len>` reads memory after the run (used to prove EM argument
order: `probe(1,"AC",2)` lands as `[sp]=1, [sp+4]=ptr, [sp+8]=2`).

## 5. M5 — build, CI, target matrix

* root `build.py`: `export(name="rp2040", deps=["plat/rp2040+all"])`, so
  `make plat/rp2040/+all` builds the platform; the platform is discovered from
  `plat/*/build.py` like every other one.
* `.github/workflows/ccpp.yml`: one cheap step after the Thumb tests - builds
  `plat/rp2040+all`, best-effort `npm install rp2040js@1.4.3` in
  `plat/rp2040/tools`, runs `tests/rp2040/run-tests.py` and accepts exit 77
  (no Node / no rp2040js / no labwired).
* `plat/rp2040/target-matrix-entry.json`: the `rp2040` entry for the parent's
  `tests/targets/runners.json`, in that file's schema (compile template
  `{ack} -m{model} {opt} -o {artifact} {source}`, artifact suffix `.uf2`,
  run through `rp2040-run.mjs --engine both`).  `scripts/target-matrix.py`
  does not exist in this tree, so the entry ships as a fragment to be pasted.

## 6. What is not modelled

* **Timing.** No cycle counts: ARMv6-M cycle behaviour is not modelled by
  either engine here, so the harness reports retired instructions (rp2040js)
  and nothing for labwired.  Peripherals that need time (UART baud, SysTick,
  timers) are configured but not observable in the output.
* **UART0 details.** rp2040js emits a byte on any DR write and reports the
  FIFO always free; labwired's PL011 is behavioural too.  The 115200 8N1
  configuration is accepted but nothing checks framing or baud.
* **XIP_SSI.** rp2040js's SSI register block accepts the boot2 writes and
  answers the status-register read with 0 (so boot2's status write and WIP
  poll take the "already programmed" path); labwired does not execute boot2 at
  all.  Neither engine models real QSPI transactions, and the XIP cache is not
  modelled in either.
* **Bootrom.** No bootrom is present in either path (rp2040js runs boot2
  directly from the flash window; labwired starts at the vector table), so the
  CRC32 check and the SRAM copy of boot2 are verified by `boot2crc.py --verify`
  and the checksum cross-check above, not by an emulator.
* **Interrupts.** The vector table covers 16 core exceptions; per-vector
  handlers are not installed beyond the shared fault trap, SysTick/NVIC are
  not used, and there are no device IRQs.
* **The C library.** See section 3: no `libc.a`, no `printf`, no Pascal or
  Modula-2 runtime; `write`/`_exit` are the hand-written ones in
  `plat/rp2040/libsys`.
* **Floating point.** The Thumb backend's float patterns call `.notimp` (the
  trap of `mach/thumb/libem`), unchanged by this platform.
* **Real hardware.** Nothing here was run on a Pico. The image is shaped like
  one (boot2 header + CRC, vector table at +0x100, UF2 family 0xe48bff56,
  `picotool info` accepts it), but the only evidence is the two emulators.
