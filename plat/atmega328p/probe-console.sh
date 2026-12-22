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
cat > init.s <<'ASSEMBLY'
.sect .text; .sect .rom; .sect .data; .sect .bss
.define avr_probe_init
.sect .text
avr_probe_init:
	ret
ASSEMBLY

for source in boot console-probe-runtime probe-begin probe-end probe-pascal-entry; do
    "$as" -u -o "$source.o" "$platform/$source.s"
done
"$as" -u -o init.o init.s
sh "$platform/../../mach/avr/libem/archive.sh" "$as" "$ACKDIR/bin/aal" libem.a

for source in console.p console.bas; do
    case $source in
        *.p) set -- -Rpc-B1; entry=probe-pascal-entry.o; expected=P ;;
        *) set --; entry=; expected=AVR ;;
    esac
    "$ack" -mem22 -O "$@" -c "$source" -o "$source.em"
    "$mcg" "$source.em" > "$source.s"
    "$as" -u -o "$source.o" "$source.s"
    if [ -n "$entry" ]; then set -- "$entry"; fi
    "$ACKDIR/lib/ack/em_led" -a0:2 -a1:2 -a2:2 -a3:8 -b0:0 -b2:0x100 \
        -o "$source.out" boot.o probe-begin.o "$@" "$source.o" console-probe-runtime.o init.o libem.a probe-end.o
    "$ACKDIR/bin/aout2hex" -b 0 -r "$source.out" "$source.hex"
    end_bss=$("$ACKDIR/bin/anm" -n "$source.out" | awk '$NF == "endbss" { print $1 }')
    node "$platform/replay-startup.mjs" "$source.hex" "$avr8js" "$expected" "$end_bss"
done
