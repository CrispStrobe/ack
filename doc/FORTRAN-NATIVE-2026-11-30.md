# Fortran native restoration evidence — 2026-11-30

The restored Fortran route has **42 successful final-artifact builds across
all 21 configured targets**, and **80 exact-output native runtime cells**
across ten target/runner profiles. Both sets cover `-O0` and `-O1`. The
[evidence index](audit/2026-11-30/fortran-native/index.json) contains the
source-file identities and hashes of the retained raw receipts.

This is component evidence from the restoration process. It is not a clean
combined-source release qualification or a WebAssembly equivalence claim.
The native staging tree began at published source `68e4084addf1bed99f559ac32c9795af71c4927a`;
its f2c component matches published `995730d86`, the runtime and fixtures
match published `b430eedae`, and the four tested i51 libc archives include
the published exit-callback repair `563f87cda`. The raw execution receipt
preserves its invocation-time checkout HEAD; the edits then present match
the subsequently published runtime source byte for byte. All compiler,
runtime archive, runner and fixture hashes recorded in that receipt still
matched when this evidence was saved.

## Observed results

| Target profile | Passing execution cells | Scope |
| --- | ---: | --- |
| Linux/i386 | 14 | Integer/short integer/arrays/powers; positive and negative controls; character and internal I/O; formatted and list input; REAL/DOUBLE/COMPLEX; named and scratch files |
| Linux/m68k | 14 | Same fixtures |
| Linux/PowerPC | 14 | Same fixtures |
| CP/M 8080 | 6 | Integer core, independent negative control, character and internal I/O |
| EM22 | 8 | Integer core, independent negative control, character/internal I/O, formatted console input |
| EMVM | 8 | Same fixtures |
| STC89 | 4 | Integer core and independent negative control |
| STC15W | 4 | Same fixtures |
| STC12 | 4 | Same fixtures |
| STC15 | 4 | Same fixtures |

All 146 runtime C units compiled for each of the 21 target profiles. The
integer fixture produced the platform's final format on all 21 targets,
including Raspberry Pi, z80bench and both 256-byte STC parts. Successful
conversion is recorded separately from execution: there is no new hardware
claim for targets without a runner in the execution table.

The integer fixture checks array initialization/indexing, default 32-bit
arithmetic, 16-bit-to-32-bit conversion, and positive and negative integer
powers. Its negative variant changes a checked sum from 70 to 71. Each
named STC runner emits exactly `00` for success and the full
`STOP 1 statement executed\n` diagnostic followed by `00` for the negative
control. Historical Fortran `STOP` exits with status zero, so status alone
would not be a valid oracle.

| Part | Intel HEX data bytes | Output limit where restrictive |
| --- | ---: | ---: |
| STC89 | 4,936 | 8,192 |
| STC15W | 5,031 | 8,185 |
| STC12 | 4,988 | 60-KiB part profile |
| STC15 | 5,066 | 60-KiB part profile |

These are decoded image sizes, not textual `.ihx` file lengths. The full
100-unit I/O runtime is retained and initialized only when used; it is not
made smaller to fit these fixtures. Native i51 uses the existing hardware/EM
trap path and does not initialize an absent Unix signal service.

## Remaining boundaries

* The full formatted-I/O fixture exceeds the STC89, STC15W and z80bench output
  limits. STC12/STC15 full-I/O RAM use is not qualified by the integer result.
* CP/M external-input probes timed out. The formatted-input image had 57,029
  file bytes and data/BSS reaching `0xfc89`; the list-input image was larger.
  The passing CP/M profile deliberately excludes that memory requirement.
* LinuxMIPS integer artifacts pass. The REAL/DOUBLE/COMPLEX probe exposed a
  separate backend failure: even `double f(float *p) { return *p; }` selected
  the missing `.c_sf_l` operation. That floating conversion repair is outside
  these receipts and must be retested after integration.
* The translator assumes four-byte REAL and eight-byte DOUBLE PRECISION.
  Targets with absent floating operations or another double representation
  receive no floating-point guarantee from integer/character fixtures.
* The runtime reports genuine errors for exclusive creation, deletion or
  scratch operations where the target system library lacks the required
  contract. See the [runtime scope](../lang/fortran/README.md).
* The native frontend in these receipts predates the later Wasm-safe variadic
  formatter change. The final package must run its own hosted/native artifact
  comparison on the combined source. No Occam or Algol 68 route is enabled by
  the Fortran changes.

The repeatable execution harness is
[`scripts/test-fortran-runtime.py`](../scripts/test-fortran-runtime.py).
To verify retained receipt integrity and source identities, run:

```sh
python3 doc/audit/2026-11-30/fortran-native/verify-evidence.py
```
