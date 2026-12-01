# Pascal saved and value-array pointer widths

Clean source `7acbc182ef3e277841928c707b3395dab31b92da` fixes three
word-sized accesses to pointer-sized values in the Pascal procedure prologue.
On word-2/pointer-4 targets, nonlocal GOTO now saves the complete stack
pointer, and conformant value-array parameters load and replace their complete
array pointers. Equal-word/pointer targets keep their existing instructions.

The GOTO descriptor was already correct: it reserves a pointer-sized local
and stores its frame offset as one signed word. The defect was the two-byte
store into that four-byte local. The runtime subsequently read all four bytes
and restored an invalid stack address. No interpreter check or conversion
trap is disabled by this repair.

## Independent execution controls

All 24 cells pass under the full EM interpreter: EM22, EM24 and EM44, two
fixtures, two optimization levels, and the original or deliberately altered
expectation. The nonlocal-GOTO fixture unwinds four recursive frames into an
enclosing procedure, checks preserved local-array data, calls a new function
after the jump, and then jumps into the program frame. The conformant-array
fixture copies arrays with different, nonzero lower bounds, modifies the
copies, accesses them through a nested procedure, and verifies that both
caller arrays remain unchanged. An altered arithmetic total selects the
specific rejection output in each fixture.

The retained pre-repair frontend fails all eight EM24 cells while passing the
16 equal-width cells. The repaired frontend was built afresh from this lane's
source with `AB_SANDBOX=no`; its source identity, exact build command, native
tool hashes, unchanged runtime hashes and all execution results are preserved
in [`audit/2026-12-01/pascal-pointer-widths`](audit/2026-12-01/pascal-pointer-widths/).
The stage uses the same explicitly reused EM22/44 runtime libraries documented
in [the I/O-width qualification](EM-IO-WIDTHS-2026-12-01.md). These are focused
compiler controls, not a fresh combined distribution qualification.

Run against a staging providing the selected models:

```sh
python3 scripts/test-pascal-pointer-widths.py \
  --staging /path/to/staging --runner /path/to/em_int \
  --target em22 --target em24 --target em44 --output .obj/pascal-pointers
```

## Genuine Algol bootstrap consequence

Before this repair, the genuine EM24 CPEM compiler reached end-of-file and
failed while returning through its nonlocal GOTO. That failure is retained.
With the repaired frontend, all five actual word-2/pointer-4 initialization
passes execute and produce relocation images. The independent 2/4 image
validator reconstructs both raw dumps for every pass, including the expected
six-byte heap displacement. No 4/4 image is reused.

The later frontend build still stops inside CPEM while compiling `a68s1ce`,
with a checked integer-overflow error. This subsequent failure is being
investigated separately; a completed 2/4 Algol frontend or target runtime is
not claimed here.
