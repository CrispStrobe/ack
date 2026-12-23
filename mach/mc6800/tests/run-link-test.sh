#!/bin/sh
#
# Link tests for mach/mc6800 (the Motorola 6800 assembler used by e6800).
#
# Assembles modules that reference each other through the low and high
# bytes of symbols, links them at the e6800 text/rom bases and checks the
# exact bytes of the image.  Also checks that the unsupported case is
# refused: .h of an external symbol plus an unaligned offset above 255,
# and a high-byte relocation into a section that is not 256-byte aligned.
#
# Run from anywhere; builds must exist in .obj/nat (override with OBJ=).
#
set -e

root=$(cd "$(dirname "$0")/../../.." && pwd)
if [ -z "${OBJ:-}" ]; then
	if [ -d "$root/.obj/nat" ]; then
		obj=$root/.obj/nat
	else
		obj=$root/.obj
	fi
else
	obj=$OBJ
fi
as=${AS:-$obj/plat/e6800/+as/as}
led=${LED:-$obj/staging/lib/ack/em_led}
lod=${LOD:-$obj/staging/bin/aslod68}
tmp=$root/.obj/mc6800-link-test

for tool in "$as" "$led" "$lod"; do
	[ -x "$tool" ] || { echo "missing $tool (build plat/e6800+all)" >&2; exit 2; }
done

mkdir -p "$tmp"
rm -f "$tmp"/*.o "$tmp"/*.out "$tmp"/*.img "$tmp"/*.err
cd "$root"

hexn() { head -c "$2" "$1" | od -An -tx1 | tr -d ' \n'; }
hexr() { tail -c +$(($2 + 1)) "$1" | head -c "$3" | od -An -tx1 | tr -d ' \n'; }

# --- two modules, cross-references in both directions ---------------------
"$as" -o "$tmp/a.o" mach/mc6800/tests/twomod-a.s
"$as" -o "$tmp/b.o" mach/mc6800/tests/twomod-b.s
"$led" -a0:256 -a1:256 -a2:256 -a3:256 -a4:256 -a5:256 -b1:0x8000 \
	-o "$tmp/twomod.out" "$tmp/a.o" "$tmp/b.o"
"$lod" "$tmp/twomod.out" "$tmp/twomod.img"

# There is no gap between the modules: a.text is at 0x8000 and b.text at
# 0x8007.  a: ldaa #target.h (0x80), ldab #target.l (0x07), jmp target;
# b: nop, ldaa #start.h (0x80), ldab #start.l (0x00), rts.
got_a=$(hexn "$tmp/twomod.img" 7)
got_b=$(hexr "$tmp/twomod.img" 7 6)
if [ "$got_a" != "8680c6077e8007" ] || [ "$got_b" != "018680c60039" ]; then
	echo "twomod: expected 8680c6077e8007 at 0x8000 and 018680c60039 at 0x8007" >&2
	echo "twomod: got      $got_a at 0x8000 and $got_b at 0x8007" >&2
	exit 1
fi
echo "ok two-module link: $got_a / $got_b"

# --- high byte of symbol+1 where the addition carries --------------------
"$as" -o "$tmp/ca.o" mach/mc6800/tests/carry-a.s
"$as" -o "$tmp/cb.o" mach/mc6800/tests/carry-b.s
"$led" -a0:256 -a1:256 -a2:256 -a3:256 -a4:256 -a5:256 -b1:0x8000 \
	-o "$tmp/carry.out" "$tmp/ca.o" "$tmp/cb.o"
"$lod" "$tmp/carry.out" "$tmp/carry.img"
# target is at 0x81FF, so target+1 is 0x8200: ldaa #0x82, ldab #0x00, rts
got_set3=$(hexn "$tmp/carry.img" 5)
if [ "$got_set3" != "8682c60039" ]; then
	echo "carry: expected 8682c60039 (ldaa #0x82, ldab #0x00, rts)" >&2
	echo "carry: got      $got_set3" >&2
	exit 1
fi
echo "ok high byte with low-byte carry: $got_set3"

# --- section-relative high byte at a non-zero page offset ----------------
"$as" -o "$tmp/localh.o" mach/mc6800/tests/localh.s
"$led" -a0:256 -a1:256 -a2:256 -a3:256 -a4:256 -a5:256 \
	-b1:0x8000 -b2:0x8100 -o "$tmp/localh.out" "$tmp/localh.o"
"$lod" "$tmp/localh.out" "$tmp/localh.img"
# .rom starts at 0x8100 and here is at 0x104 into it, i.e. 0x8204.
got_set2=$(hexn "$tmp/localh.img" 5)
if [ "$got_set2" != "8682c60439" ]; then
	echo "localh: expected 8682c60439 (ldaa #0x82, ldab #0x04, rts)" >&2
	echo "localh: got      $got_set2" >&2
	exit 1
fi
echo "ok section-relative high byte: $got_set2"

# --- the same with a small offset, after another module -------------------
"$as" -o "$tmp/smallh.o" mach/mc6800/tests/smallh.s
"$led" -a0:1 -a1:1 -a2:1 -a3:1 -a4:1 -a5:1 \
	-b1:0x80e7 -b2:0x80f9 -o "$tmp/smallh.out" "$tmp/a.o" "$tmp/b.o" "$tmp/smallh.o"
"$lod" "$tmp/smallh.out" "$tmp/smallh.img"
# The three texts take 18 bytes; .rom follows at 0x80f9 and here is 8 bytes
# into it, at 0x8101.
got_small=$(hexr "$tmp/smallh.img" 13 5)
if [ "$got_small" != "8681c60139" ]; then
	echo "smallh: expected 8681c60139 (ldaa #0x81, ldab #0x01, rts)" >&2
	echo "smallh: got      $got_small" >&2
	exit 1
fi
echo "ok section-relative high byte without alignment: $got_small"

# --- refusals ------------------------------------------------------------
if "$as" -o "$tmp/bad.o" mach/mc6800/tests/bad-ext-off.s 2> "$tmp/bad.err"; then
	echo "bad-ext-off: assembler accepted an unrelocatable high byte" >&2
	exit 1
fi
grep -q "cannot be relocated" "$tmp/bad.err" || {
	echo "bad-ext-off: wrong diagnostic:" >&2; cat "$tmp/bad.err" >&2; exit 1; }
echo "ok assembler refuses .h of external symbol + unaligned offset >255: $(cat "$tmp/bad.err")"

"$led" -a0:2 -a1:256 -a2:2 -a3:2 -a4:2 -a5:2 \
	-b1:0x8000 -b2:0x9002 -o "$tmp/localh-bad.out" "$tmp/localh.o" 2> "$tmp/led.err" && {
	echo "led accepted a high-byte relocation into an unaligned section" >&2
	exit 1
}
grep -q "256-byte aligned" "$tmp/led.err" || {
	echo "led: wrong diagnostic:" >&2; cat "$tmp/led.err" >&2; exit 1; }
echo "ok led refuses unaligned high-byte target: $(cat "$tmp/led.err")"
