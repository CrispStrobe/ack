# MINIX68K binary64 qualification

Run the binary64 fixture on an already staged compiler and bounded 68000
runner with a fresh evidence directory.

```sh
python3 scripts/test-minix68k-pilot.py --binary64 \
  --staging /path/to/ack --runner /path/to/minix68k-runner \
  --compiler-receipt /path/to/compiler-build.json \
  --runner-build-receipt /path/to/runner-build.json \
  --output /path/to/new-binary64-evidence
```

The same executable for each of `-O0` and `-O1` runs at
`$10000` and `$30000`. The readable EM must contain binary64 add,
subtract, multiply, divide, negation and comparison. Success requires
a relocated 68000 guest, exit zero, empty standard error and the exact
41-byte output. The first 40 bytes are five big-endian IEEE binary64
values. The final byte records less-than, greater-than and equality
in bits 0 through 2. A second check applies a one-bit change in the
expected quotient to an observed successful run and requires rejection.

The harness retains fixture and build identities, compile
commands, readable EM, executable hashes and raw guest observations
in the existing pilot receipt layout. It records failing observations
before deciding whether the four cells passed. This covers finite
binary64 arithmetic and comparison. Algol 68 startup, float conversion
and decomposition, special values and the hosted target matrix remain
separate acceptance work.

Add `--software-binary64` to link the canary explicitly with the six
base-68000 helpers. This mode compiles the integer kernels from `mach/proto/fp`,
uses the `m68k2` byte order, and retains the linked ACK object and symbol
listing before conversion to a MINIX image. The symbol check requires the
six canary helpers and verifies that the monolithic 68881 archive member
stayed out of the link. This mode changes only the canary link. Installed
target archives and the ordinary pilot still use their current runtime.

Use `--algol-software` in place of `--binary64` to check the original Algol 68
hello and runtime programs and the signed conversion and `frexp` fixture.
This mode adds the three conversion and exponent helpers. Use a staged SDK
with the corrected m68k32 static initializer layout in its MINIX68K Algol
runtime archive. For the two Algol images, the harness passes `=16384` to
the existing converter to reserve stack and heap space.

Each fixture runs at both optimization levels and load addresses. The
Algol runtime must report 18 checks and zero failures, and the conversion
fixture must write the exact 42-byte record. A changed arithmetic check
provides a negative control that still exits zero. The output oracle
must reject its report of one failure.
