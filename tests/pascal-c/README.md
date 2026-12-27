# Calling C from ACK Pascal and Pascal from C

The [Pascal program](main.p) owns startup, standard input and output,
the array and the exit code. It calls [C](bridge.c) through an `extern`
declaration. C walks the array and calls [a Pascal function](adjust.p)
for each element. The three files compile independently.

## Try it on EM44

Start in the source checkout with an [installed or staged SDK](../../doc/WORKFLOWS.md)
and an absolute `ACKDIR`. Use a fresh directory for the objects.

```sh
src="$PWD/tests/pascal-c"
mkdir -p .obj
mkdir .obj/pascal-c
(
    cd .obj/pascal-c
    "$ACKDIR/bin/ack" -mem44 -O1 -c "$src/main.p"
    "$ACKDIR/bin/ack" -mem44 -O1 -c "$src/bridge.c"
    "$ACKDIR/bin/ack" -mem44 -O1 -c "$src/adjust.p"
    "$ACKDIR/bin/ack" -mem44 -.p -o program main.m bridge.m adjust.m
    printf '1 3 -10\n' | "$ACKDIR/lib/ack/em_int" program
)
```

Expect `3 -70010 -10 99990` and exit zero. The first number is the count
returned by C. The other three are the resulting Pascal array elements.
The object-only link needs `-.p` to select the Pascal startup and libraries.
At `-O0` the default EM44 object suffix is `.k` instead of `.m`.
For Linux/i386 use `-mlinux386` throughout, link the three `.o` files and
run the executable with `qemu-i386`.

## Call contract

This example uses ACK's default Pascal dialect and ACK C with four-byte
integers and pointers. Both targets align integers on four-byte boundaries.
The Pascal compiler trusts the external declaration. Keep the arguments
in the following order.

| Pascal | C | Meaning |
| --- | --- | --- |
| `version: integer` | `int version` | Interface version 1 |
| `count: integer` | `int count` | Exactly three elements |
| `var data: vector` | `int *data` | Borrowed contiguous storage. Pascal index 1 is C index 0. |
| `delta: integer` | `int delta` | Signed adjustment in the range −10 to 10 |

The fixed array has no length descriptor. C gets its first address, checks
the version, count and alignment, then passes each element by address to
`adjust(var value: integer; delta: integer): integer`. This is a named
module function with no enclosing procedure or hidden static link. C
retains no pointers and allocates no storage. The caller initializes all
values within the safe addition range.

C returns −1 for a version mismatch, −2 for a count mismatch and −4 for
misalignment. The Pascal function rejects an invalid delta with −3 before
the first write. C propagates that result. The program prints the signed
result and array, then exits with the positive error number. Inputs are
three valid decimal integers. The tests cover the version, count and delta
errors. They supply aligned storage in every case.

## Run the regression

On Linux with GNU Make, the [host dependencies](../../doc/WORKFLOWS.md#build-on-linux)
and `qemu-user`, run the following from the source root.

```sh
make PLATS="em22 em44 linux386" NINJA="ninja -j2" +quick-tools plat/linux386/+all
python3 tests/pascal-c/check.py --staging .obj/staging --report .obj/pascal-c.json
```

For a quick SDK with EM22 and EM44 only, pass `--em-only`. The
[checker](check.py) tests both `-O0` and `-O1`. It validates the image
format, exact stdout, empty stderr and process exit. The large version,
count and delta would all be accepted if truncated to 16 bits. Omitting
either provider must produce a link error naming the missing symbol.
A compile-time width assertion rejects this C bridge on EM22.

The report records SHA-256 digests of the sources, driver, runners, objects
and images. This example covers the fixed ACK calling convention above.
Foreign object formats, nested procedure parameters, language-specific
strings, exceptions and other memory layouts need separate adapters.

## Release SDK replay

The [December 2026 report](../../doc/audit/2026-12-27/pascal-c.json)
covers the macOS arm64 rc.3 compiler. For that run, the EM interpreter
ran locally and a complete Debian i386 guest ran the Linux executables.
The commands above use QEMU user mode for routine Linux checks.

To repeat the system test, use the Debian 12 i386 netboot kernel and
initial RAM disk identified by the report. Append a gzip-compressed
`newc` archive containing the two executables and an executable shell
script called `replay`. Select it with `rdinit=/replay console=ttyS0`.
Use the recorded QEMU machine settings with `-kernel`, `-initrd`,
`-display none -serial stdio -monitor none -no-reboot`. No host disk
or network is needed.

For each executable, run every input line from the report with a final
newline. Capture stdout and stderr in separate files, save the exit
status immediately and send the two files as base64 over the serial
console. This keeps the terminal's newline conversion out of the byte
comparison. Power down the guest after all twelve processes finish.
