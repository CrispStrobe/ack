#!/bin/sh
set -eu

: "${OBJ:?Set OBJ to the ACK native build containing the EM22 and AVR tools}"
obj=$(CDPATH= cd -- "$OBJ" && pwd)
export ACKDIR="$obj/staging"
ack="$ACKDIR/bin/ack"
mcg="$obj/mach/avr/+mcg/mcg"
as="$obj/mach/avr/+as/as"
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
cd "$work"

cat > call.p <<'PASCAL'
program call;
procedure light; extern;
begin
  light
end.
PASCAL

cat > hello.bas <<'BASIC'
10 PRINT "AVR"
20 END
BASIC

for source in call.p hello.bas; do
    "$ack" -mem22 -O -c "$source" -o "$source.em"
    "$mcg" "$source.em" > "$source.s"
    "$as" -u -o "$source.avr.o" "$source.s"
    test -s "$source.avr.o"
done

echo 'ACK Pascal and ACK EM BASIC both assembled into native AVR objects'
