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
# python3, node and avr8js (npm install avr8js@0.21.1 --prefix .obj/avrjs).
# Skips (exit 77) when a tool is missing.
#
#   OBJ=.obj/nat sh mach/avr/tests/run.sh

set -e
cd "$(dirname "$0")"
root=$(cd ../../.. && pwd -P)
OBJ=${OBJ:-$root/.obj/nat}
ACKDIR=${ACKDIR:-$OBJ/staging}
MCG=${MCG:-$OBJ/mach/avr/+mcg/mcg}
AS=${AS:-$OBJ/mach/avr/+as/as}
LED=${LED:-$OBJ/util/led/+led/led}
AVR8JS_DIR=${AVR8JS_DIR:-$root/.obj/avrjs}
work=${WORK:-$OBJ/tmp/avr-test}

for tool in avr-gcc avr-as avr-ld avr-objcopy python3 node; do
	if ! command -v "$tool" > /dev/null 2>&1; then
		echo "skip: $tool not found"
		exit 77
	fi
done
if [ ! -x "$ACKDIR/bin/ack" ] || [ ! -x "$MCG" ] || [ ! -x "$AS" ] || \
    [ ! -x "$LED" ] || [ ! -x "$ACKDIR/bin/aout2hex" ]; then
	echo "skip: ACK build, $MCG, $AS, $LED or aout2hex not found"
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
if grep -Eq 'call [.](add|sub|and|or|eor)4' "$work/live-long.ack.s"; then
	echo "FAIL: live-long uses a helper for add, sub, and, or or xor"
	exit 1
fi
echo "PASS: setjmp and live-through long arithmetic compile"

# Linked setjmp/longjmp image. The compiled setjmp.c uses blm, which mcg
# turns into a call to libem's .bls4 helper. Assemble everything with ACK's
# assembler (as -u makes the unresolved helper call external), link with
# .text at 0 and .data at 0x100 (the fixture stub copies .data into SRAM),
# convert with aout2hex -r and execute in avr8js.
"$ACKDIR/bin/ack" -mem22 -c setjmp.c \
    -I"$root/lang/cem/libcc.ansi/headers" -o "$work/sj-test.o"
"$MCG" "$work/sj-test.o" > "$work/sj-test.ack.s"
"$AS" -u -o "$work/sj-lib.avr.o" "$work/setjmp.ack.s"
"$AS" -u -o "$work/sj-test.avr.o" "$work/sj-test.ack.s"
"$AS" -u -o "$work/sj-libem.avr.o" "$root/mach/avr/libem/libem.s"
"$AS" -u -o "$work/sj-stub.o" setjmp-stub.s
"$AS" -u -o "$work/sj-end.o" "$root/plat/atmega328p/probe-end.s"
"$LED" -a0:2 -a1:2 -a2:2 -a3:8 \
    -b0:0 -b2:0x100 \
    -o "$work/sj.out" "$work/sj-stub.o" "$work/sj-test.avr.o" \
    "$work/sj-lib.avr.o" "$work/sj-libem.avr.o" "$work/sj-end.o"
"$ACKDIR/bin/aout2hex" -b 0 -r "$work/sj.out" "$work/sj.hex"
sj=$(AVR8JS_DIR="$AVR8JS_DIR" node avr-run.mjs "$work/sj.hex" 200000)
echo "ACK setjmp: $sj"
case "$sj" in
	*"exit=42") ;;
	*) echo "FAIL: linked setjmp image did not return 42"; exit 1 ;;
esac
echo "PASS: linked setjmp/longjmp image exits with 42 in avr8js"

# Two separately compiled modules: constant offsets into objects of the other
# module, and long negation.
for module in modules modules-data; do
	"$ACKDIR/bin/ack" -mem22 -c "$module.c" -o "$work/$module.o"
	"$MCG" "$work/$module.o" > "$work/$module.ack.s"
	"$AS" -u -o "$work/$module.avr.o" "$work/$module.ack.s"
done
"$LED" -a0:2 -a1:2 -a2:2 -a3:8 -b0:0 -b2:0x100 \
    -o "$work/modules.out" "$work/sj-stub.o" "$work/modules.avr.o" \
    "$work/modules-data.avr.o" "$work/sj-libem.avr.o" "$work/sj-end.o"
"$ACKDIR/bin/aout2hex" -b 0 -r "$work/modules.out" "$work/modules.hex"
modules=$(AVR8JS_DIR="$AVR8JS_DIR" node avr-run.mjs "$work/modules.hex" 200000)
echo "ACK modules: $modules"
case "$modules" in
	*"exit=42") ;;
	*) echo "FAIL: linked two-module image did not return 42"; exit 1 ;;
esac
echo "PASS: offsets into another module and long negation return 42 in avr8js"

# C names that would otherwise be assembler tokens or clash with startup.
"$ACKDIR/bin/ack" -mem22 -c names.c -o "$work/names.o"
"$MCG" "$work/names.o" > "$work/names.ack.s"
"$AS" -u -o "$work/names.avr.o" "$work/names.ack.s"
"$LED" -a0:2 -a1:2 -a2:2 -a3:8 -b0:0 -b2:0x100 \
    -o "$work/names.out" "$work/sj-stub.o" "$work/names.avr.o" \
    "$work/sj-libem.avr.o" "$work/sj-end.o"
"$ACKDIR/bin/aout2hex" -b 0 -r "$work/names.out" "$work/names.hex"
names=$(AVR8JS_DIR="$AVR8JS_DIR" node avr-run.mjs "$work/names.hex" 200000)
echo "ACK names: $names"
case "$names" in
	*"exit=42") ;;
	*) echo "FAIL: image with instruction names did not return 42"; exit 1 ;;
esac
echo "PASS: C functions named like instructions return 42 in avr8js"

# The caller's stack after longjmp.
"$ACKDIR/bin/ack" -mem22 -c stackptr.c \
    -I"$root/lang/cem/libcc.ansi/headers" -o "$work/stackptr.o"
"$MCG" "$work/stackptr.o" > "$work/stackptr.ack.s"
"$AS" -u -o "$work/stackptr.avr.o" "$work/stackptr.ack.s"
"$LED" -a0:2 -a1:2 -a2:2 -a3:8 -b0:0 -b2:0x100 \
    -o "$work/stackptr.out" "$work/sj-stub.o" "$work/stackptr.avr.o" \
    "$work/sj-lib.avr.o" "$work/sj-libem.avr.o" "$work/sj-end.o"
"$ACKDIR/bin/aout2hex" -b 0 -r "$work/stackptr.out" "$work/stackptr.hex"
stackptr=$(AVR8JS_DIR="$AVR8JS_DIR" node avr-run.mjs "$work/stackptr.hex" 200000) || true
echo "ACK stack pointer: $stackptr"
case "$stackptr" in
	*"exit=42") ;;
	*) echo "FAIL: the stack or jump of longjmp is wrong"; exit 1 ;;
esac
echo "PASS: the stack is right after longjmp in avr8js"

# Switches are lowered to compares, and their descriptors must not take SRAM.
"$ACKDIR/bin/ack" -mem22 -c switch.c -o "$work/switch.o"
"$MCG" "$work/switch.o" > "$work/switch.ack.s"
if grep -q '[.]data[1248]' "$work/switch.ack.s"; then
	echo "FAIL: unused switch descriptors were emitted"; exit 1
fi
"$AS" -u -o "$work/switch.avr.o" "$work/switch.ack.s"
"$LED" -a0:2 -a1:2 -a2:2 -a3:8 -b0:0 -b2:0x100 \
    -o "$work/switch.out" "$work/sj-stub.o" "$work/switch.avr.o" \
    "$work/sj-libem.avr.o" "$work/sj-end.o"
"$ACKDIR/bin/aout2hex" -b 0 -r "$work/switch.out" "$work/switch.hex"
switch=$(AVR8JS_DIR="$AVR8JS_DIR" node avr-run.mjs "$work/switch.hex" 200000)
echo "ACK switch: $switch"
case "$switch" in
	*"exit=42") ;;
	*) echo "FAIL: linked switch image did not return 42"; exit 1 ;;
esac
echo "PASS: switches return 42 without descriptors in SRAM"

# run_fixture NAME LIMIT [SOURCE]: NAME.c returns 42, or the number of a failed
# check.
run_fixture() {
	"$ACKDIR/bin/ack" -mem22 -c "${3:-$1.c}" \
	    -I"$root/lang/cem/libcc.ansi/headers" -o "$work/$1.o"
	"$MCG" "$work/$1.o" > "$work/$1.ack.s"
	"$AS" -u -o "$work/$1.avr.o" "$work/$1.ack.s"
	"$LED" -a0:2 -a1:2 -a2:2 -a3:8 -b0:0 -b2:0x100 \
	    -o "$work/$1.out" "$work/sj-stub.o" "$work/$1.avr.o" \
	    "$work/sj-lib.avr.o" "$work/sj-libem.avr.o" "$work/sj-end.o"
	"$ACKDIR/bin/aout2hex" -b 0 -r "$work/$1.out" "$work/$1.hex"
	result=$(AVR8JS_DIR="$AVR8JS_DIR" node avr-run.mjs "$work/$1.hex" "$2") || true
	echo "ACK $1: $result"
	case "$result" in
		*"exit=42") ;;
		*) echo "FAIL: $1 did not return 42"; exit 1 ;;
	esac
}

# Shift counts are one word, also for a long.
run_fixture shifts 20000000
echo "PASS: int and long shifts return 42 in avr8js"

# Offsets around 63, arguments and results, and locals across a longjmp.
run_fixture frames 20000000
run_fixture calls 20000000
run_fixture landing 20000000
run_fixture pointers 20000000
run_fixture addresses 20000000
echo "PASS: frames, calls, landing, pointers and addresses return 42 in avr8js"

# Distances around what brcc reaches, and around what rjmp reaches.
python3 -I branches.py $(seq 8 27) > "$work/near.c"
run_fixture near 20000000 "$work/near.c"
for size in 622 627 633; do
	python3 -I branches.py $size > "$work/far$size.c"
	run_fixture far$size 20000000 "$work/far$size.c"
done
echo "PASS: branches near their limits return 42 in avr8js"

# Volatile locals keep their stores; other locals need no frame.
"$ACKDIR/bin/ack" -mem22 -c volatile.c -o "$work/volatile.o"
"$MCG" "$work/volatile.o" > "$work/volatile.s"
count() {
	sed -n "/^_$1:/,/^ret\\|^jmp/p" "$work/volatile.s" | grep -c "$2" || true
}
kept="$(count keep '^st') $(count keep_word '^st') $(count keep_word '^ldd* r.*[YZ]')"
dropped=$(count drop '^std\|^ldd')
if [ "$kept" != "4 4 4" ] || [ "$dropped" != 0 ]; then
	echo "FAIL: volatile: $kept accesses instead of 4 4 4, $dropped frame accesses"
	exit 1
fi
echo "PASS: volatile locals keep their accesses"

# A statement that only reads a volatile object reads each byte once.  The
# loads through SP+3 to SP+6 fetch the parameters.
for optimise in -O0 -O; do
	while read -r expect statement; do
		"$ACKDIR/bin/ack" -mem22 $optimise "-DREAD=$statement" -c reads.c \
		    -o "$work/reads.o" </dev/null
		"$MCG" "$work/reads.o" > "$work/reads.s"
		loads=$(grep '^ld[ds]* r\|^in r[0-9]*, 46' "$work/reads.s" |
		    grep -c -v 'Z+[3-6]$' || true)
		if [ "$loads" != "$expect" ]; then
			echo "FAIL: reads: $optimise '$statement': $loads loads instead of $expect"
			exit 1
		fi
	done <<-'READS'
		1 SPSR
		1 (void)SPSR
		2 TCNT1
		4 wide
		1 *p
		1 (void)*p
		1 r->data
		1 *p, 7
		2 r->flag
	READS
done
echo "PASS: statements that only read a volatile object read it"

# The global optimiser accepts blocks that cannot be reached; it used to abort.
"$ACKDIR/bin/ack" -mem22 -O4 -c unreachable.c -o "$work/unreachable.o"
"$MCG" "$work/unreachable.o" > "$work/unreachable.s"
echo "PASS: code that cannot be reached compiles at -O4"

# A 16-bit I/O register takes its high byte first, also through a pointer.
cat > "$work/io16.c" <<'EOF'
void set(unsigned v) { *(volatile unsigned *)0x84 = v; }
EOF
cat > "$work/io16p.c" <<'EOF'
void put(volatile unsigned *p, unsigned v) { *p = v; }
EOF
for name in io16 io16p; do
	"$ACKDIR/bin/ack" -mem22 -c "$work/$name.c" -o "$work/$name.o"
	"$MCG" "$work/$name.o" > "$work/$name.s"
done
stores=$(cat "$work/io16.s" "$work/io16p.s" | grep '^st' |
    sed 's/^st[sd]* *\([^,]*\),.*/\1/' | tr '\n' ' ')
if [ "$stores" != "133 132 Z+1 Z " ]; then
	echo "FAIL: io16: stores to $stores"
	exit 1
fi
echo "PASS: 16-bit I/O registers take their high byte first"

# Compile and link calls to all four long division helpers. The fixture
# checks signed truncation, remainder sign and the full unsigned range.
"$ACKDIR/bin/ack" -mem22 -c divrem.c -o "$work/divrem.o"
"$MCG" "$work/divrem.o" > "$work/divrem.ack.s"
for helper in dvi4 dvu4 rmi4 rmu4; do
	if ! grep -q "call \\.$helper" "$work/divrem.ack.s"; then
		echo "FAIL: divrem did not call .$helper"
		exit 1
	fi
done
"$AS" -u -o "$work/divrem.avr.o" "$work/divrem.ack.s"
"$AS" -u -o "$work/divrem-stub.o" divrem-stub.s
"$LED" -a0:2 -a1:2 -a2:2 -a3:8 -b0:0 -b2:0x100 -b3:0x100 \
    -o "$work/divrem.out" "$work/divrem-stub.o" "$work/divrem.avr.o" "$work/sj-libem.avr.o"
"$ACKDIR/bin/aout2hex" -b 0 -r "$work/divrem.out" "$work/divrem.hex"
divrem=$(AVR8JS_DIR="$AVR8JS_DIR" node avr-run.mjs "$work/divrem.hex" 200000)
echo "ACK divrem: $divrem"
case "$divrem" in
	*"exit=42") ;;
	*) echo "FAIL: linked long division image did not return 42"; exit 1 ;;
esac

# Direct helper ABI regression for boundaries that are undefined in C:
# zero-divisor policy and INT32_MIN / -1.  Generate rawdivrem.s from the
# case table in rawdivrem.py; it calls the four helpers with the operands in
# r16-r19 and r20-r23, verifies SP, and checks every byte of r16-r19.
python3 rawdivrem.py "$work/rawdivrem.s"
"$AS" -u -o "$work/rawdivrem.o" "$work/rawdivrem.s"
"$LED" -a0:2 -a1:2 -a2:2 -a3:8 -b0:0 -b2:0x100 -b3:0x100 \
    -o "$work/rawdivrem.out" "$work/divrem-stub.o" \
    "$work/rawdivrem.o" "$work/sj-libem.avr.o"
"$ACKDIR/bin/aout2hex" -b 0 -r "$work/rawdivrem.out" "$work/rawdivrem.hex"
rawdivrem=$(AVR8JS_DIR="$AVR8JS_DIR" node avr-run.mjs "$work/rawdivrem.hex" 300000)
echo "ACK raw divrem: $rawdivrem"
case "$rawdivrem" in
	*"exit=42") ;;
	*) echo "FAIL: raw long division helper ABI image did not return 42"; exit 1 ;;
esac
echo "PASS: raw long division helper ABI returns 42 in avr8js"

# Optional simavr cross-check: convert the ACK Intel HEX image to ELF for the
# existing simavr-exit harness.  An installed simavr that fails to build or
# replay fails the test; skip only when its dependencies are absent.
if ! command -v cc > /dev/null 2>&1 || \
    ! command -v pkg-config > /dev/null 2>&1 || \
    ! pkg-config --exists simavr libelf 2>/dev/null; then
	echo "skip: cc, pkg-config or simavr/libelf not available"
else
	avr-objcopy -I ihex -O elf32-avr "$work/rawdivrem.hex" "$work/rawdivrem.elf.o"
	printf 'SECTIONS { .text 0x0 : { *(.sec1) } }\n' > "$work/rawdivrem.ld"
	avr-ld -T "$work/rawdivrem.ld" -o "$work/rawdivrem.elf" "$work/rawdivrem.elf.o"
	cc -std=c99 -Wall -Wextra -Werror simavr-exit.c \
	    $(pkg-config --cflags --libs simavr libelf) -o "$work/simavr-exit"
	simraw=$("$work/simavr-exit" "$work/rawdivrem.elf")
	echo "simavr raw divrem: $simraw"
	echo "PASS: raw long division helper ABI returns 42 in simavr"
fi

# 1. EM22 object from the ACK C front end, then ACK's mcgg output.
"$ACKDIR/bin/ack" -mem22 -c prog.c -o "$work/prog.o"
"$MCG" "$work/prog.o" > "$work/prog.ack.s"

# 2. ACK assembler syntax -> GNU as syntax: .sect -> .section, no `!`
#    comments, `_main` -> `main` for stub.s, and GNU as needs the names that
#    ACK exports declared global.
to_gas() {
	sed -e 's/[[:space:]]*!.*$//' \
	    -e 's/^[.]sect [.]text; .*$/.text/' \
	    -e 's/^[.]sect /.section /' \
	    -e 's/^[.]define /.global /' \
	    -e '/^[.]extern _main$/d' \
	    -e 's/^_main:$/.global main\nmain:/' "$1"
}
to_gas "$work/prog.ack.s" > "$work/prog.gas.s"
to_gas "$root/mach/avr/libem/libem.s" > "$work/libem.gas.s"

# 3. Assemble/link with GNU tools and run on avr8js. stub.s comes first so its
#    _start sits at address 0 (avr8js starts at program word 0).
avr-gcc -mmcu=atmega328p -nostartfiles -nostdlib -Wl,--defsym=__trap=0 \
    stub.s "$work/prog.gas.s" "$work/libem.gas.s" -o "$work/ack.elf"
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
