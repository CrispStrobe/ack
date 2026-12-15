# AMIGA-02a base-68000 CPU preflight receipt

A retained diagnostic compiled a two-module C fixture with the ACK Darwin
arm64 SDK at `-O0` for `linux68000` and ran its initialized bytes on a
standalone Musashi base-68000 runner. The result is a fixed-address feasibility
check for the ACK backend. AMIGA-02a still requires a shared platform contract
and a repeatable CPU-only gate.

## Compiler identity

- ACK source `31da8062daf7d07aa9103a64e17cd454a1e29b34`, Git tree
  `a3f08e80ffbb4338e3264e9857b6d23274a2ac5b`.
- Darwin arm64 SDK version `0.1.0-rc.1` from rehearsal run
  49128376124, Darwin arm64 package job 151126905656.
  [Rehearsal run](https://github.com/CrispStrobe/ack/actions/runs/49128376124)
- The release audit identifies the staged SDK as
  `ack-31da8062daf7d07aa9103a64e17cd454a1e29b34-darwin-arm64.tar.gz`,
  17,265,892 bytes, SHA-256
  `03d21ffc3439c0a7f2dfb3e77ae226600d57d87caed695e22a5c0ecc60cd9194`.
  [Complete rehearsal audit](audit/2026-12-13/release-rehearsal-31da8062-complete.json)

## Fixture and observations

The [Linux68000 descriptor](../plat/linux68000/descr) uses `mach/m68k4`
and a four-byte EM word, C `int`, C `long` and pointer. The retained callee
has a four-byte alignment directive and an `a6` frame. It reads the 32-bit
integer at `8(a6)` and pointer at `12(a6)` and returns the sum in `d0`. The
caller releases eight argument bytes and stores the result in a global.
The callee also reads `-40(sp)` with `tst.b`. These observations cover this
call shape under the existing Linux68000 compiler configuration.

The script compiled the caller and callee separately, assembled a minimal
startup, linked at `$1000` with `em_led` and used `aelflod -m4 -b` to get an
ELF32 big-endian intermediate. It extracted the initialized bytes from the
entry address through the end of the first load segment. The segment had
four additional bytes of zero-initialized memory. The startup clears the
global, calls the fixture and writes the return and global values to
`$F000` and `$F004` before executing `stop #0x2700`.

The independent harness sets `M68K_CPU_TYPE_68000`, fills 64 KiB with `$A5`,
injects the reset PC `$1000` and supervisor stack pointer `$E000`, and runs
without an OS adapter. It checks memory range and alignment, caps instruction
callbacks at 1,000, requests 10,000 execution cycles and checks PC and SP
against the fixture's ranges. Success requires writes to both result
addresses, a restored SP, matching values and a preserved stack canary.

| Fixture | Retained result |
| --- | --- |
| Original source | Return and global both 42 in 25 instruction callbacks |
| Edited source | Return and global both 48 in 25 instruction callbacks |
| Omitted global clear, illegal instruction, branch loop | All three refused with exit status 2 |

Both positive cases sampled a 24-byte SP drop before instructions. The
`tst.b -40(sp)` probe is a memory access beyond the sampled drop and must
be included separately when sizing stack memory.

The retained evidence includes the C and assembly inputs, emitted assembly,
image extraction script, harness source and original result log. Its
`result.txt` SHA-256 is
`c4af1d0b0df04158a16db522448c4c9adb190f39846476e01a1f403cdff0fb06`.
The original probe images, compiled harness and harness build command
would be needed to reproduce the original run byte for byte.

## Remaining acceptance

- **Independent CPU-only gate.** Version the inputs and runner build, pin
  the CPU configuration and audit the selected Musashi and SoftFloat
  notices. The linked [Musashi source tree](../plat/linux68k/emu/musashi)
  at the SDK source revision is
  `1d8c46dbd2f6a062af0562e4fbdb0ab981b0d91c`. Publish a fresh CPU-only
  receipt for the shared bare artifact, including dirty BSS, two-module
  relocation, signed and unsigned arithmetic, invalid instruction and
  image rejection, and execution limits. Use two load addresses for a
  relocatable artifact and declare the load address for a fixed image.
- **Amiga machine acceptance.** RETRO-00 must supply the agreed memory,
  load, entry, vector, interrupt and output/termination contracts. The
  diagnostic addresses above are fixture inputs. The bare image needs
  independent full-system OCS boot evidence under AMIGA-01/05. AMIGA-03
  separately requires actual relocated HUNK execution with the agreed
  AmigaOS loader, Exec and DOS ABI.
