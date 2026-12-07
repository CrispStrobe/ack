#!/bin/sh
#
# Link tests for mach/6500.
#
# Assembles modules that reference each other through the low and high
# bytes of symbols, links them at the eater65c02 ROM base and checks the
# exact bytes of the image.  Also checks that the unsupported case is
# refused: .h of an external symbol plus an unaligned offset above 255,
# and a high-byte relocation into a section that is not 256-byte aligned.
#
# Run from anywhere; builds must exist in .obj/nat (override with OBJ=).
#
set -e

root=$(cd "$(dirname "$0")/../../.." && pwd)
obj=${OBJ:-$root/.obj/nat}
as=${AS:-$obj/mach/6500/+as/as}
led=${LED:-$obj/util/led/+led/led}
lod=${LOD:-$obj/staging/bin/a65lod}
tmp=$root/.obj/6500-link-test

for tool in "$as" "$led" "$lod"; do
	[ -x "$tool" ] || { echo "missing $tool (build mach/6500+as util/led+led util/amisc+a65lod)" >&2; exit 2; }
done

mkdir -p "$tmp"
rm -f "$tmp"/*.o "$tmp"/*.out "$tmp"/*.rom "$tmp"/*.err
cd "$root"

hexn() { head -c "$2" "$1" | od -An -tx1 | tr -d ' \n'; }
hexr() { tail -c +$(($2 + 1)) "$1" | head -c "$3" | od -An -tx1 | tr -d ' \n'; }

# --- two modules, cross-references in both directions ---------------------
"$as" -o "$tmp/a.o" mach/6500/tests/twomod-a.s
"$as" -o "$tmp/b.o" mach/6500/tests/twomod-b.s
"$led" -a0:256 -a1:256 -a2:256 -a3:256 -a4:256 -b0:0x8000 \
	-o "$tmp/twomod.out" "$tmp/a.o" "$tmp/b.o"
"$lod" -v "$tmp/twomod.out" "$tmp/twomod.rom" 2> "$tmp/twomod.lod"

# Every module starts on a 256-byte boundary (ALIGNSECT): a.text is at
# 0x8000 and b.text at 0x8100.  a: lda #>target (0x81), ldx #<target (0x00),
# jmp target; b: nop, lda #>start (0x80), ldx #<start (0x00), rts.
got_a=$(hexn "$tmp/twomod.rom" 7)
got_b=$(hexr "$tmp/twomod.rom" 256 6)
if [ "$got_a" != "a981a2004c0081" ] || [ "$got_b" != "eaa980a20060" ]; then
	echo "twomod: expected a981a2004c0081 at 0x8000 and eaa980a20060 at 0x8100" >&2
	echo "twomod: got      $got_a at 0x8000 and $got_b at 0x8100" >&2
	exit 1
fi
echo "ok two-module link: $got_a / $got_b"

# --- high byte of symbol+1 where the addition carries --------------------
"$as" -o "$tmp/ca.o" mach/6500/tests/carry-a.s
"$as" -o "$tmp/cb.o" mach/6500/tests/carry-b.s
"$led" -a0:1 -a1:256 -a2:256 -a3:256 -a4:256 -b0:0x8000 \
	-o "$tmp/carry.out" "$tmp/ca.o" "$tmp/cb.o"
"$lod" "$tmp/carry.out" "$tmp/carry.rom"
# target is at 0x81FF, so target+1 is 0x8200: lda #0x82, ldx #0x00, rts
got_set3=$(hexn "$tmp/carry.rom" 5)
if [ "$got_set3" != "a982a20060" ]; then
	echo "carry: expected a982a20060 (lda #0x82, ldx #0x00, rts)" >&2
	echo "carry: got      $got_set3" >&2
	exit 1
fi
echo "ok high byte with low-byte carry: $got_set3"

# --- section-relative high byte at a non-zero page offset ----------------
"$as" -o "$tmp/localh.o" mach/6500/tests/localh.s
"$led" -a0:256 -a1:256 -a2:256 -a3:256 -a4:256 \
	-b0:0x8000 -b1:0x9000 -o "$tmp/localh.out" "$tmp/localh.o"
"$lod" "$tmp/localh.out" "$tmp/localh.rom"
got_set2=$(hexn "$tmp/localh.rom" 5)
if [ "$got_set2" != "a991a20460" ]; then
	echo "localh: expected a991a20460 (lda #0x91, ldx #0x04, rts)" >&2
	echo "localh: got      $got_set2" >&2
	exit 1
fi
echo "ok section-relative high byte: $got_set2"

# --- refusals ------------------------------------------------------------
if "$as" -o "$tmp/bad.o" mach/6500/tests/bad-ext-off.s 2> "$tmp/bad.err"; then
	echo "bad-ext-off: assembler accepted an unrelocatable high byte" >&2
	exit 1
fi
grep -q "cannot be relocated" "$tmp/bad.err" || {
	echo "bad-ext-off: wrong diagnostic:" >&2; cat "$tmp/bad.err" >&2; exit 1; }
echo "ok assembler refuses .h of external symbol + unaligned offset >255: $(cat "$tmp/bad.err")"

if "$led" -a0:2 -a1:2 -a2:2 -a3:2 -a4:2 -b0:0x8000 -b1:0x9002 \
	-o "$tmp/localh-bad.out" "$tmp/localh.o" 2> "$tmp/led.err"; then
	echo "led accepted a high-byte relocation into an unaligned section" >&2
	exit 1
fi
grep -q "256-byte aligned" "$tmp/led.err" || {
	echo "led: wrong diagnostic:" >&2; cat "$tmp/led.err" >&2; exit 1; }
echo "ok led refuses unaligned high-byte target: $(cat "$tmp/led.err")"
