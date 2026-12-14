# ACK 0.1.0-rc.1

This release candidate brings the CrispStrobe fork of the Amsterdam
Compiler Kit to Linux x86-64 and Windows x64. It includes the native
compiler driver, language frontends and target libraries. The available
downloads list any additional macOS and WebAssembly builds.

## Highlights

- Compile for 8051 and STC microcontrollers, Raspberry Pi Pico and
  Cortex-M targets. ACK can produce Intel HEX, raw binary and UF2 files.
  The STC results come from emulation. Physical boards still need testing.
- Build Windows PE32 console programs. All 13 native Windows fixtures
  matched the expected output, error stream and exit status, including
  the minimal program that returns 42.
- Compile Pascal units separately with `-c`. Units share the program's
  input and output streams and can inherit parameters from their
  interface declarations. The linker diagnoses a missing program entry.
- Create files on DOS386 with the attributes supplied by the caller.
  The regression tests run under DOSBox-X with CWSDPMI.
- Use the full EM interpreter on supported POSIX hosts for 64-bit integer
  operations and source stepping. Compact EMVM users can opt into direct
  multiplication independently of wrapping loop optimization.
- Execute exact signed eight-byte division and remainder on native full
  EM22/24/44 and the WebAssembly EM22/44 runner. Quotients truncate toward
  zero; nonzero remainders keep the dividend's sign. Division retains
  checked overflow and masked recovery.
- Convert signed and unsigned whole-word integers through eight bytes in
  full EM22/24/44. Mixed conversions preserve the selected overflow and
  low-bit policies; invalid source and destination widths are rejected
  independently. Integer-to-binary32/binary64 conversions round once to
  nearest with ties to even, including values above JavaScript's exact
  integer range.
- Convert binary32/binary64 formats deterministically, preserving signed
  zero and defined NaN payload behavior. Floating-to-integer conversions
  truncate before checking signed bounds. With conversion checks masked
  or disabled, `CFI` retains finite low bits and produces zero for nonfinite
  input. `CFU` follows this nontrapping value policy in every check/mask setting.
  The compact optimizers preserve invalid-width diagnostics and observable
  signalling-NaN round trips. Public WebAssembly execution covers EM22/44;
  EM24 remains an explicit public-runner refusal.
- Write valid 6502 Intel HEX checksums at nonzero ROM bases. Invalid numeric
  options and windows outside the 16-bit address space are rejected before
  replacing an output file.
- Convert linked ACK images to ELF32 with checked field widths and section
  and segment bounds. Invalid headers and layouts are rejected before
  replacing an output file; truncated input and output failures are reported.
- Convert AVR flash images with `aihexlod` without crashing on objects with
  more than 65 symbols. Flash and host seek limits are checked before
  replacing output, and truncated input or failed writes return an error.
  The existing base-zero flash selection remains unchanged.
- Convert linked images to PE32 with checked section layout, file extents
  and declared data offsets. Invalid layouts preserve an existing output
  file. Standard input and output use seekable temporary files, and input
  and output paths that refer to the same file are refused.
- Read archives with either padding convention for an odd symbol index.
  The archiver checks final symbol positions before replacing a file.

## Check the download

Download `SHA256SUMS` and the packages you want into one directory.
With GNU coreutils, use `sha256sum --check --ignore-missing SHA256SUMS`
for a partial download. Check that every file you downloaded is listed
as OK. For the complete set, use `sha256sum --strict --check SHA256SUMS`.
The packages and installer are unsigned.

After extracting the Linux archive, run the following in its parent
directory.

```sh
export ACKDIR="$PWD/ack"
"$ACKDIR/bin/ack" --version
```

The version line ends with `0.1.0-rc.1`. See the [getting started guide](https://github.com/CrispStrobe/ack/blob/891e676b8a97a133aae49a0d0fa030cb2c0bb7a4/README.md#run-your-first-program)
for C, Pascal and Modula-2 examples.

## Limits

The Linux x86-64 release baseline permits glibc requirements up to 2.34
and uses `libconfig.so.9` for EGO optimization at `-O2` and above.
The package manifest records the actual ELF requirements. Install the
matching runtime and run `"$ACKDIR/bin/ack-check-runtime"` before compiling.

Install the Windows SDK in a path without spaces. It omits CP/M and the
POSIX full EM interpreter. The Windows console target's `unlink()` and
`gettimeofday()` still return -1. The compact EMVM host runner is a
separate build. Native Apple Silicon code generation remains experimental
and outside this SDK. A macOS arm64 compiler package identifies the host
that runs ACK.

The exact eight-byte EM operations do not enable C `long long` by default
on the EM22/24/44 targets. Full formatted-I/O, serialization and small-target
capacity qualification remain separate work. The native EM24 interpreter's
passing tests do not imply public WebAssembly EM24 execution.

See the [changelog](https://github.com/CrispStrobe/ack/blob/891e676b8a97a133aae49a0d0fa030cb2c0bb7a4/CHANGELOG.md) for details and the target matrix
for the tested and skipped configurations.

This staged build omits macOS arm64 compiler archive. Their builds did not finish. They may be added to this release later.
