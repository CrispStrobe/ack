# Native Algol 68 runtime restoration — 2026-11-30

The historical Algol 68 frontend now compiles source into compact EM, links
against its complete rebuilt runtime, and executes real Linux i386 programs.
This is the next milestone after the separately recorded Pascal bootstrap,
five initialization passes and nine-module Algol compiler restoration.

This remains an isolated probe. It does not install an advertised ACK driver
route or claim an Algol 68 WebAssembly stage, other target profiles, or full
language conformance. The native source-to-execution evidence is now real.

## Repairs and ABI

The runtime contains 87 historical Pascal objects, 20 C objects and 12 EM
objects. The probe builds all 119 using the restored CPEM compiler, real
tailoring utility, current ACK tools, and the 4-byte word/pointer, 8-byte
real profile. The historical runtime dummy Pascal main is removed at the
EM boundary, leaving its globals and actual Algol startup intact. The
existing startup adapter translates the historical global-base/offset table
to current Pascal external-file pointers; cleanup now consumes that same
current ABI. Runtime allocation uses real Pascal allocation and collection.

Two recovered Pascal declaration punctuation errors prevented compilation.
`MAXR` now returns the target C `DBL_MAX`; its former fallback returned zero.
The SQRT wrapper declared `_sqrt` but called `_sqt` without a declaration,
so C interpreted the real result as an integer. It now has the actual typed
prototype. ENTIER now floors negative fractions between -1 and 0 as well
as larger negative values.

String comparison now examines actual characters and then lengths instead
of comparing whole machine words, which exposed endianness and padding.
The EM tailoring branch returns Boolean values 0/1, as generated EM Boolean
operators require. The other historical tailoring branches retain their
original Boolean sign convention. Tests cover equal dynamic strings,
substring equality, ordering at a differing character, both prefix
directions, and inequality.

Execution also required the independently tested i386 `str 0` operand-stack
barrier. Before it, Algol startup returned through a corrupted frame before
any output. The frame fix and its C/EM positive, negative and preceding-
backend crash controls are committed separately.

## Executed evidence

The tiny source prints `ACK Algol 68`. The larger fixture checks 18 results:
integer sums and products, a recursive procedure, arrays and bounds,
division/remainder and integer powers, the six string comparisons, real
multiplication, square root, negative real powers and two negative floor
cases. Both fixtures pass at O0 and O1 with exact stdout, empty stderr and
exit 0. Changing the independently expected integer sum from 91 to 92
reports exactly `Failed check 1` and one failure at both optimizations.
The historical runtime exits 0 after its completion message, so the oracle
checks all output bytes, including the deliberate failed-check message.

The successful hello output is:

```text
STARTING ...
ACK Algol 68

 ... AND YET ANOTHER ALGOL68 PROGRAM RUNS TO COMPLETION
```

The runtime archive, executable, source and tool hashes, exact commands,
listings, and six execution cells are recorded in
[audit/2026-11-30/a68-runtime/index.json](audit/2026-11-30/a68-runtime/index.json)
and its compressed qualification record.

```sh
python3 scripts/probe-a68-runtime.py \
  --ackdir /path/to/ack/staging \
  --frontend /path/to/probe-a68-bootstrap-full-frontend-output \
  --backend /path/to/i386-ncg-with-INN-and-STR0-fixes \
  --runner /path/to/qemu-i386 \
  --workdir /path/to/generated/a68-runtime
```

## Next qualification boundary

A portable hosted frontend still requires a genuine EM 4/4 execution host
with floating-point operations, argv, ordinary files and sufficient memory.
The restricted 2/2 EM runner is insufficient. Work is continuing with the
full historical C interpreter, a matching 4/4 Pascal/C system runtime, and
the actual Algol compiler load image. Only execution and native/hosted
artifact equality can qualify that route. Other target-runtime profiles
need their own tailoring, links and runtime checks.
