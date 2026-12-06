#!/bin/sh
# Build and run the Pascal and Modula-2 hello programs on the Z80 route
# (plat/z80native) and on the i80 route (plat/z80bench), and require the
# outputs to agree.  The i80 images run on the 8080 runner; the z80 images
# need scripts/z80native-run.py and an interpreter with the z80 package.
#
#   sh scripts/z80native-languages.sh <staged-bin/ack> <8080-runner> <python>
set -e
root=$(cd "$(dirname "$0")/.." && pwd)
ack=$1
emu=$2
py=${3:-python3}
work=${WORK:-$root/.obj/z80native-languages}
mkdir -p "$work"

status=0
for src in hello.p hello.mod; do
	base=${src%.*}
	for route in z80bench z80native; do
		ACKDIR=$(dirname "$(dirname "$ack")") "$ack" -m$route \
			"$root/plat/z80native/tests/$src" -o "$work/$base.$route.bin"
	done
	i80=$("$emu" "$work/$base.z80bench.bin")
	z80=$("$py" "$root/scripts/z80native-run.py" "$work/$base.z80native.bin" 2>/dev/null)
	if [ "$i80" = "$z80" ]; then
		printf 'ok %-9s %s\n' "$src" "$(printf '%s' "$z80" | tr '\n' '/')"
	else
		printf 'FAIL %-9s i80=%s z80=%s\n' "$src" "$i80" "$z80"
		status=1
	fi
done
exit $status
