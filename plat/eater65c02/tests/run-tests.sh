#!/bin/sh
# Run the M4 acceptance programs on bw-board's 6502 machine model.
# Usage: sh plat/eater65c02/tests/run-tests.sh [ACKDIR]
set -e
root=$(cd "$(dirname "$0")/../../.." && pwd)
S=${1:-$root/.obj/nat/staging}
out=$root/.obj/eater65c02-tests
mkdir -p "$out"

fail=0
check() {
	name=$1
	ext=$2
	expect=$3
	ACKDIR=$S "$S/bin/ack" -meater65c02 "$root/plat/eater65c02/tests/$name.$ext" \
		-o "$out/$name.rom" || { echo "FAIL $name: compile"; fail=1; return; }
	got=$(node "$root/plat/eater65c02/tools/run-rom.mjs" "$out/$name.rom" | sed -n 1p)
	if [ "$got" = "$expect" ]; then
		echo "ok   $name: $got"
	else
		echo "FAIL $name: expected '$expect', got '$got'"
		fail=1
	fi
}

check hello42 c 42
check fib c 55
check arrays c 285
check structs c 25
# Pascal writes integers in a six-wide field
check hello p "    42"

# The M4 acceptance edit: same program, 42 -> 48.
sed 's/"42\\n"/"48\\n"/' "$root/plat/eater65c02/tests/hello42.c" > "$out/hello48.c"
if ACKDIR=$S "$S/bin/ack" -meater65c02 "$out/hello48.c" -o "$out/hello48.rom" 2>/dev/null; then
	got=$(node "$root/plat/eater65c02/tools/run-rom.mjs" "$out/hello48.rom" | sed -n 1p)
	if [ "$got" = 48 ]; then
		echo "ok   hello48: $got"
	else
		echo "FAIL hello48: expected '48', got '$got'"
		fail=1
	fi
else
	echo "FAIL hello48: compile"
	fail=1
fi

# Whole-output comparison, for the arithmetic regression test.
checkfile() {
	name=$1
	ACKDIR=$S "$S/bin/ack" -meater65c02 "$root/plat/eater65c02/tests/$name.c" \
		-o "$out/$name.rom" || { echo "FAIL $name: compile"; fail=1; return; }
	node "$root/plat/eater65c02/tools/run-rom.mjs" "$out/$name.rom" \
		> "$out/$name.out" 2>/dev/null
	if diff -u "$root/plat/eater65c02/tests/$name.expected" "$out/$name.out"; then
		echo "ok   $name: format"
	else
		echo "FAIL $name: output differs"
		fail=1
	fi
}

checkfile arith
exit $fail
