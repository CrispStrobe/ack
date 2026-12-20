#!/bin/sh
# mach/avr oracle test (TASK-AVR.md M2).
#
# Compiles prog.c to EM22 with the ACK front end, runs ACK's mach/avr mcg
# code generator on the EM, translates the ACK assembler syntax to GNU as
# syntax, then assembles and links it with GNU avr-gcc/avr-as and executes the
# image on avr8js. The same program built by avr-gcc itself is run through the
# same stub as a control.
#
# Requires: an ACK native build (see TASK-AVR.md), avr-gcc/avr-as/avr-objcopy,
# node and avr8js (npm install avr8js@0.21.1 --prefix .obj/avrjs).
# Skips (exit 77) when a tool is missing.
#
#   OBJ=.obj/nat sh mach/avr/tests/run.sh

set -e
cd "$(dirname "$0")"
root=$(cd ../../.. && pwd -P)
OBJ=${OBJ:-$root/.obj/nat}
ACKDIR=${ACKDIR:-$OBJ/staging}
MCG=${MCG:-$OBJ/mach/avr/+mcg/mcg}
AVR8JS_DIR=${AVR8JS_DIR:-$root/.obj/avrjs}
work=${WORK:-$OBJ/tmp/avr-test}

for tool in avr-gcc avr-as avr-ld avr-objcopy node; do
	if ! command -v "$tool" > /dev/null 2>&1; then
		echo "skip: $tool not found"
		exit 77
	fi
done
if [ ! -x "$ACKDIR/bin/ack" ] || [ ! -x "$MCG" ]; then
	echo "skip: ACK build or $MCG not found"
	exit 77
fi
if [ ! -d "$AVR8JS_DIR/node_modules/avr8js" ]; then
	echo "skip: avr8js not installed in $AVR8JS_DIR"
	exit 77
fi

mkdir -p "$work"

# Regression checks for the C runtime code generation fixes: setjmp's GTO
# descriptors share an EM label across three loads, and long arithmetic must
# survive a live-through left operand. Both used to fail in the AVR mcg
# register allocator; these compile-only checks need no avr-gcc.
"$ACKDIR/bin/ack" -mem22 -c "$root/lang/cem/libcc.ansi/core/setjmp/setjmp.e" \
    -o "$work/setjmp.o"
"$MCG" "$work/setjmp.o" > "$work/setjmp.ack.s"

cat > "$work/live-long.c" <<'EOF'
long combine(long a, long b)
{
    long c = a - b;
    long d = a + b;
    long e = a & b;
    long f = a | b;
    long g = a ^ b;
    return a + c + d + e + f + g;
}
int main(void) { return combine(100000L, 20000L) != 0; }
EOF
"$ACKDIR/bin/ack" -mem22 -c "$work/live-long.c" -o "$work/live-long.o"
"$MCG" "$work/live-long.o" > "$work/live-long.ack.s"
for helper in add4 sub4 and4 or4 eor4; do
	if ! grep -q "call \\.$helper" "$work/live-long.ack.s"; then
		echo "FAIL: live-long did not call .$helper"
		exit 1
	fi
done
echo "PASS: setjmp and live-through long arithmetic compile"

# 1. EM22 object from the ACK C front end, then ACK's mcgg output.
"$ACKDIR/bin/ack" -mem22 -c prog.c -o "$work/prog.o"
"$MCG" "$work/prog.o" > "$work/prog.ack.s"

# 2. ACK assembler syntax -> GNU as syntax: .sect -> .section, `!` comments
#    -> `;`, and GNU as needs the procedure label declared global (ACK's
#    assembler exports symbols by default).
sed -e 's/^[.]sect /.section /' \
    -e '/^[.]extern main$/d' \
    -e 's/^!\(.*\)$/;\1/' \
    -e 's/^main:$/.global main\nmain:/' \
    "$work/prog.ack.s" > "$work/prog.gas.s"

# 3. Assemble/link with GNU tools and run on avr8js. stub.s comes first so its
#    _start sits at address 0 (avr8js starts at program word 0).
avr-gcc -mmcu=atmega328p -nostartfiles -nostdlib stub.s "$work/prog.gas.s" -o "$work/ack.elf"
avr-objcopy -O ihex "$work/ack.elf" "$work/ack.hex"
ack=$(AVR8JS_DIR="$AVR8JS_DIR" node avr-run.mjs "$work/ack.hex")
echo "ACK mcg: $ack"

# 4. Control: the same program compiled by avr-gcc, same stub and runner.
avr-gcc -mmcu=atmega328p -Os -nostartfiles -nostdlib stub.s prog.c -o "$work/gcc.elf"
avr-objcopy -O ihex "$work/gcc.elf" "$work/gcc.hex"
gcc=$(AVR8JS_DIR="$AVR8JS_DIR" node avr-run.mjs "$work/gcc.hex")
echo "avr-gcc: $gcc"

case "$ack" in
	*"exit=42") ;;
	*) echo "FAIL: ACK image did not return 42"; exit 1 ;;
esac
case "$gcc" in
	*"exit=42") ;;
	*) echo "FAIL: avr-gcc control did not return 42"; exit 1 ;;
esac
echo "PASS: both images exit with 42"
