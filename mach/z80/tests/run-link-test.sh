#!/bin/sh
# Two-module relocatable link test for the Z80 assembler.
#
# The Z80 assembler is an old-style RELOCATION assembler (like mach/i80/as and
# unlike the ASLD-mode 6500/6800 ones): each module is an out.h object with
# section headers and relocation records, and led lays the sections out and
# patches the references.  This test assembles two small modules which refer
# to each other in text and data, links them with em_led, converts the result
# with aslod and compares the exact image bytes.  When the 8080 assembler of
# an existing platform is available it assembles the equivalent 8080 source
# and must produce the same bytes, proving the two object formats agree.
#
# Needs the built binaries, e.g.
#   .obj/nat/mach/z80/+as/as, .obj/nat/staging/lib/ack/em_led,
#   .obj/nat/staging/bin/aslod
# Override with AS= LED= ASLOD= I80AS= WORK=.
#
#   sh mach/z80/tests/run-link-test.sh

set -e

root=$(cd "$(dirname "$0")/../../.." && pwd)
AS=${AS:-$root/.obj/nat/mach/z80/+as/as}
LED=${LED:-$root/.obj/nat/staging/lib/ack/em_led}
ASLOD=${ASLOD:-$root/.obj/nat/staging/bin/aslod}
I80AS=${I80AS:-$root/.obj/nat/staging/lib/ack/z80bench/as}
WORK=${WORK:-$root/.obj/z80-link-test}

for f in "$AS" "$LED" "$ASLOD"; do
	[ -x "$f" ] || { echo "missing $f" >&2; exit 2; }
done

rm -rf "$WORK"
mkdir -p "$WORK/i80"
cd "$WORK"

cat > a.s <<'EOF'
.sect .text
.sect .rom
.sect .data
.sect .bss
.define _a
.sect .text
_a:
	ld hl,_b
	ret
.sect .data
_d1:
	.data2 _b
.sect .bss
.comm _cv,4
EOF

cat > b.s <<'EOF'
.sect .text
.sect .rom
.sect .data
.sect .bss
.define _b
.sect .text
_b:
	ld de,_a
	jp _a
.sect .data
_d2:
	.data2 _a
EOF

hexof() {
	od -An -v -tx1 "$1" | tr -d ' \n'
}

# _a at 0: ld hl,_b (21 04 00), ret (c9); _b at 4: ld de,_a (11 00 00),
# jp _a (c3 00 00); .data follows: .data2 _b = 04 00, .data2 _a = 00 00.
# .bss is not part of the image.
expected=210400c9110000c3000004000000

"$AS" -u -o a.o a.s
"$AS" -u -o b.o b.s
"$LED" -a0:1 -a1:1 -a2:1 -a3:1 -o out a.o b.o
"$ASLOD" -l 32768 out > img.bin

got=$(hexof img.bin)
[ "$got" = "$expected" ] || {
	echo "FAIL z80 two-module link: got $got want $expected" >&2
	exit 1
}
echo "ok z80 two-module link: $got"

# Same program in 8080 syntax through an existing i80 assembler.
if [ -x "$I80AS" ]; then
	cd i80
	cat > a.s <<'EOF'
.sect .text
.sect .rom
.sect .data
.sect .bss
.define _a
.sect .text
_a:
	lxi h,_b
	ret
.sect .data
_d1:
	.data2 _b
.sect .bss
.comm _cv,4
EOF
	cat > b.s <<'EOF'
.sect .text
.sect .rom
.sect .data
.sect .bss
.define _b
.sect .text
_b:
	lxi d,_a
	jmp _a
.sect .data
_d2:
	.data2 _a
EOF
	"$I80AS" -u -o a.o a.s
	"$I80AS" -u -o b.o b.s
	"$LED" -a0:1 -a1:1 -a2:1 -a3:1 -o out a.o b.o
	"$ASLOD" -l 32768 out > img.bin
	i80got=$(hexof img.bin)
	[ "$i80got" = "$expected" ] || {
		echo "FAIL i80 comparison: got $i80got want $expected" >&2
		exit 1
	}
	echo "ok i80 assembler produces the same image: $i80got"
else
	echo "skip i80 comparison: no $I80AS"
fi
