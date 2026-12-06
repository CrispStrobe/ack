#!/bin/sh
#
# Two-module link test for mach/6500.
#
# Assembles two modules that reference each other through the low and high
# bytes of symbols, links them at the eater65c02 ROM base and checks the
# exact bytes of the image.  Also checks that both unsupported cases are
# refused: .h of an external symbol plus a non-page-aligned offset, and a
# high-byte relocation into a section that is not 256-byte aligned.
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

hex() { od -An -tx1 "$1" | tr -d ' \n'; }

# --- two modules, cross-references in both directions ---------------------
"$as" -o "$tmp/a.o" mach/6500/tests/twomod-a.s
"$as" -o "$tmp/b.o" mach/6500/tests/twomod-b.s
"$led" -a0:256 -a1:256 -a2:256 -a3:256 -a4:256 -b1:0x8000 \
	-o "$tmp/twomod.out" "$tmp/a.o" "$tmp/b.o"
"$lod" -v "$tmp/twomod.out" "$tmp/twomod.rom" 2> "$tmp/twomod.lod"

# a.text (0x8000): lda #>target, ldx #<target, jmp target
# a.text is 7 bytes, so b.text is at 0x8007: nop, lda #>start, ldx #<start, rts
expect_set1=a980a2074c0780eaa980a20060
got_set1=$(dd if="$tmp/twomod.rom" bs=1 count=13 2>/dev/null | od -An -tx1 | tr -d ' \n')
if [ "$got_set1" != "$expect_set1" ]; then
	echo "twomod: expected $expect_set1" >&2
	echo "twomod: got      $got_set1" >&2
	exit 1
fi
echo "ok two-module link: $got_set1"

# --- section-relative high byte at a non-zero page offset ----------------
"$as" -o "$tmp/localh.o" mach/6500/tests/localh.s
"$led" -a0:256 -a1:256 -a2:256 -a3:256 -a4:256 \
	-b1:0x8000 -b2:0x9000 -o "$tmp/localh.out" "$tmp/localh.o"
"$lod" "$tmp/localh.out" "$tmp/localh.rom"
got_set2=$(dd if="$tmp/localh.rom" bs=1 count=5 2>/dev/null | od -An -tx1 | tr -d ' \n')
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
echo "ok assembler refuses .h of external symbol + offset: $(cat "$tmp/bad.err")"

if "$led" -a0:2 -a1:2 -a2:2 -a3:2 -a4:2 -b1:0x8000 -b2:0x9002 \
	-o "$tmp/localh-bad.out" "$tmp/localh.o" 2> "$tmp/led.err"; then
	echo "led accepted a high-byte relocation into an unaligned section" >&2
	exit 1
fi
grep -q "256-byte aligned" "$tmp/led.err" || {
	echo "led: wrong diagnostic:" >&2; cat "$tmp/led.err" >&2; exit 1; }
echo "ok led refuses unaligned high-byte target: $(cat "$tmp/led.err")"
