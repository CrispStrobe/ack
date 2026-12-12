#!/bin/sh
set -eu

: "${OBJ:?Set OBJ to the ACK native build containing the EM22 and AVR tools}"
: "${AVR8JS_DIR:?Set AVR8JS_DIR to the local avr8js installation parent}"
obj=$(CDPATH= cd -- "$OBJ" && pwd)
platform=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
avr8js=$(CDPATH= cd -- "$AVR8JS_DIR" && pwd)
export ACKDIR="$obj/staging"
ack="$ACKDIR/bin/ack"
mcg="$obj/mach/avr/+mcg/mcg"
as="$obj/mach/avr/+as/as"
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
cd "$work"

cat > console.p <<'PASCAL'
program Console;
procedure uartwrite(value: integer); extern;
begin
  uartwrite(80);
  uartwrite(10)
end.
PASCAL
cat > console.bas <<'BASIC'
10 PRINT "AVR"
20 END
BASIC
cat > begin.s <<'ASSEMBLY'
.sect .text; .sect .rom; .sect .data; .sect .bss
.define begdata, begbss
.sect .data
begdata:
.sect .bss
begbss:
ASSEMBLY
cat > end.s <<'ASSEMBLY'
.sect .text; .sect .rom; .sect .data; .sect .bss
.define endrom, enddata, endbss
.sect .rom
endrom:
.sect .data
enddata:
.sect .bss
endbss:
ASSEMBLY
cat > pascal-entry.s <<'ASSEMBLY'
.sect .text; .sect .rom; .sect .data; .sect .bss
.define main
.extern _m_a_i_n
.sect .text
main:
	jmp _m_a_i_n
ASSEMBLY

"$as" -u -o boot.o "$platform/boot.s"
"$as" -u -o runtime.o "$platform/console-probe-runtime.s"
for source in begin end pascal-entry; do
    "$as" -u -o "$source.o" "$source.s"
done

for source in console.p console.bas; do
    case $source in
        *.p) set -- -Rpc-B1; entry=pascal-entry.o; expected=P ;;
        *) set --; entry=; expected=AVR ;;
    esac
    "$ack" -mem22 -O "$@" -c "$source" -o "$source.em"
    "$mcg" "$source.em" > "$source.s"
    "$as" -u -o "$source.o" "$source.s"
    if [ -n "$entry" ]; then set -- "$entry"; fi
    "$ACKDIR/lib/ack/em_led" -a0:2 -a1:2 -a2:2 -a3:8 -b0:0 -b2:0x100 \
        -o "$source.out" boot.o begin.o "$@" "$source.o" runtime.o end.o
    "$ACKDIR/bin/aout2hex" -b 0 -r "$source.out" "$source.hex"
    end_bss=$("$ACKDIR/bin/anm" -n "$source.out" | awk '$NF == "endbss" { print $1 }')
    node "$platform/replay-startup.mjs" "$source.hex" "$avr8js" "$expected" "$end_bss"
done
