# Portable Algol 68 bootstrap and native targets — 2026-11-30

The actual Algol 68 compiler can now be built and executed using the native
full EM interpreter throughout. No QEMU process is required by this route.
The resulting compact EM also executes with the complete historical Algol
runtime on Linux i386 and Linux PowerPC, including real arithmetic, arrays,
recursive procedures and strings. Modern installed build recipes and other
targets are the next qualification step; these probe results alone do not
advertise a driver or hosted language route.

## The complete interpreter bootstrap

`scripts/probe-a68-em44.py` prepares a private 4-byte word/pointer profile,
with 2-byte shorts and 8-byte doubles, and builds the C, Pascal, system and
end libraries from the current sources. The generic EM end markers now use
the selected word/pointer widths instead of hardcoded 2/2 declarations.
The modern Pascal compiler builds CPEM and the tailoring utility as actual
EM44 programs. CPEM remains a Pascal compiler; the Algol frontend is the
separate set of nine generated Pascal modules.

`scripts/probe-a68-bootstrap.py --host em44 --full-frontend` runs the real
CPEM, tailor, allocator controls, all five initialization programs, paired
dump comparisons and final Algol frontend through `util/int`. Every stage
uses the original language implementation with the documented ABI adapters.
The paired heaps differ by eight bytes, and the five relocation masks contain
136, 283, 1138, 1855 and 1855 pointer entries. The final initialization image
is 78,760 bytes. The final compiler emits a 361-byte hello program and a
133-byte clean listing, with exit 0. No success stub or unverified translated
compiler substitutes for any stage.

The strict interpreter exposed an unsigned-to-signed conversion in Pascal's
signed division helper. The separately tested runtime repair keeps the
unsigned calling convention and uses unsigned magnitudes without an
out-of-range cast. Division by zero and MIN/-1 still trap. The EM seek
argument-width and unbounded string-format corrections are also prerequisites.

## Target-independent code emission

Historical literal string headers were emitted by reading a host packed
record as words. The restored frontend emits each field at its declared EM
width, so the target assembler supplies its byte order. The stack bitmap now
has a canonical numeric encoding; the target runtime's short-field ordering
matches that encoding on either byte order.

Procedure results must also obey the EM return-area lifetime. The historical
frontend generated `CAI; ASP; LIN; LFR`. Only ASP, BRA and GTO preserve that
area, as specified by `doc/em/dspace.nr`; LIN may destroy it. PowerPC's line
update legitimately used the return registers and exposed wrong recursive
and array values. All three call-generation paths now fetch a result onto
the operand stack before updating the source line. The backend needs no
special exemption.

## Execution and negative controls

Linux i386 and Linux PowerPC each pass six exact-output cells: hello, the
18-check runtime fixture, and its deliberately wrong sum oracle, all at O0
and O1. Before the result-lifetime repair, PowerPC failed the sum, recursive
factorial and function-filled array checks. After it, all 18 results are
correct. The negative oracle still reports exactly check 1 and one failure,
so the harness does not accept a generic zero exit as evidence.

The syntax and type fixtures reject with status 1 and useful source listings.
The compiler prints `MISSING UNIT` or `ILLEGAL MODE FOR THIS POSITION`, then
`BAD PROGRAM - ABORTED`. Its real error counter already calls the abort
routine; no wrapper parsing is needed. A missing initialization image is
also rejected by the Pascal file runtime. The native/Wasm wrapper additionally
checks its image paths for useful diagnostics.

Source/tool hashes, exact commands, initialization evidence, all execution
cells and the preceding PowerPC failure are preserved under
`doc/audit/2026-11-30/a68-portable/`. Each compressed record is independently
hashed in its index. The checked-in scripts reproduce the generated artifacts;
no bootstrap executable or raw image is checked in as a trusted compiler seed.
