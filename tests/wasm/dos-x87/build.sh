#!/bin/sh
# Build the DOS parent, startup probe, status controls and floating guests.
set -eu
root=$(cd "$(dirname "$0")/../../.." && pwd)
export ACKDIR=$(cd "${ACKDIR:-$root/.obj/staging}" && pwd)
ack="$ACKDIR/bin/ack"
mkdir "${1:?supply a fresh output directory}"
cd "$1"
"$ack" -mmsdos86 -DTARGET386=1 -o RUNNER.COM "$root/tests/occam/dos-runner.s"
"$ack" -mmsdos86 -o DPMIPRB.COM "$root/tests/wasm/dos-dpmi-probe.s"
"$ack" -mmsdos386 -.c -o zero.exe "$root/tests/wasm/dos386-control.s"
"$ack" -mmsdos386 -.c -DGUEST_EXIT_ONE -o one.exe "$root/tests/wasm/dos386-control.s"
# The Algol driver writes a listing beside its input.
cp "$root/tests/wasm/dos-x87/rectangle.8" "$root/tests/a68-bootstrap/runtime.8" .
for opt in 0 1; do
    "$ack" -mmsdos386 -O"$opt" -o "area$opt.exe" rectangle.8
    "$ack" -mmsdos386 -O"$opt" -o "algol$opt.exe" runtime.8
    "$ack" -mmsdos386 -O"$opt" -o "basic$opt.exe" "$root/lang/basic/test/test37.bas"
done
