# DOS386 floating-point replay

Use this opt-in test to distinguish a working DOS loader from a machine
that can execute x87 instructions. It runs **native ACK output** under
FreeDOS. The historical Wasm package has [separate loader evidence](../../../doc/WASM-DOS386-LOADER-QUALIFICATION.md).

## Prepare the inputs

- Use an ACK installation with `msdos86` and `msdos386`, including the
  Algol 68S and BASIC frontends and runtimes. See the [build guide](../../../doc/WORKFLOWS.md).
- Install Node.js, `unzip` and `qemu-system-i386` with TCG and the
  `isa-debug-exit` device. Set `QEMU_I386` to override the system emulator.
- Put [freedos-1200.img](https://github.com/CrispStrobe/brickwright-media-lab/blob/23e7838ab732a5f0a1a2c15ebfe468e1bfe31403/projects/dos-guest-media/freedos-1200.img)
  and [cwsdpmi.zip](https://github.com/CrispStrobe/brickwright-media-lab/blob/c84d85eba292ea27665c6851087754b2a33c961b/projects/dos-guest-media/cwsdpmi.zip)
  in one directory. The script checks the floppy and extracted extender
  against fixed SHA-256 digests. It never writes to the original media.
- Use [Brickwright](https://github.com/CrispStrobe/brickwright/tree/0f350d79e6bc0f9756b8520a980404a75f9f3ece)
  for its FAT helper and free 386 ROMs. Supply the root of
  [cw-board](https://github.com/CrispStrobe/cw-board/tree/5d479028886f67c7c046ef72abac71b9966be921)
  with its dependencies installed separately. The links pin the inputs
  used in the replay. The board directory must contain `src/index.js`.

## Build and run

From the ACK checkout, adjust the three external paths and use fresh
guest and report directories. On macOS use `gmake` for GNU Make.
Skip the first two commands if `ACKDIR` already points to a suitable SDK.

```sh
make PLATS="em22 em44 msdos86 msdos386" NINJA="ninja -j2" +quick-tools plat/msdos86/+all plat/msdos386/+all
export ACKDIR="$PWD/.obj/staging"
mkdir -p .obj
sh tests/wasm/dos-x87/build.sh .obj/guests
node tests/wasm/dos-x87/run.mjs .obj/guests /path/to/media \
    /path/to/brickwright /path/to/cw-board .obj/dos-report
```

Each case starts with a fresh floppy. The report directory contains the
modified QEMU disks and `report.json`. It records the input SHA-256 hashes
and raw DOS output in hexadecimal. The FAT helper stamps files with the
current time, so compare guest hashes across builds. The disk hash identifies
the initial floppy shared by both emulators for that case.
The script stops at the first mismatch.
A complete run has ten rows with `passed` set to `true`.

## Interpret the results

| Cases | QEMU with a Pentium CPU | Guarded 386 |
| --- | --- | --- |
| `zero`, `one` | Same output, DOS termination words `00 00` and `01 00` | Must match QEMU exactly |
| `area0/1`, `algol0/1`, `basic0/1` | Exact transcripts and normal completion at both optimization levels | DPMI ready, then an explicit x87 refusal before any child status |
| `loader` | Skip the probe and launch without CWSDPMI. Expect the stub diagnostic and `ff 00`. | Omitted |
| `probe` | Probe without CWSDPMI. Require startup failure before the launcher runs. | Omitted |

QEMU runs for up to 30 seconds per boot. Its process status 85 comes from
the final port write in `EXITVM.COM`. Read `RESULT.BIN` for the actual DOS
child status. The guarded model has an 18-million-step limit. A timeout,
generic CPU fault or missing status alone cannot satisfy its x87 check.
