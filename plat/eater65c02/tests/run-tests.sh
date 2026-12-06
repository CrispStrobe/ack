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
	expect=$2
	ACKDIR=$S "$S/bin/ack" -meater65c02 "$root/plat/eater65c02/tests/$name.c" \
		-o "$out/$name.rom" || { echo "FAIL $name: compile"; fail=1; return; }
	got=$(node "$root/plat/eater65c02/tools/run-rom.mjs" "$out/$name.rom" | sed -n 1p)
	if [ "$got" = "$expect" ]; then
		echo "ok   $name: $got"
	else
		echo "FAIL $name: expected '$expect', got '$got'"
		fail=1
	fi
}

check hello42 42
check fib 55
check arrays 285
check structs 25
exit $fail
