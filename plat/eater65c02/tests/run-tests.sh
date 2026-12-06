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
exit $fail
