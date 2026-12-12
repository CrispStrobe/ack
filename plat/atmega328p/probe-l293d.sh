#!/bin/sh
set -eu

: "${OBJ:?Set OBJ to the ACK native build containing the EM22 and AVR tools}"
: "${CRISPLIB:?Set CRISPLIB to the CrispLib checkout}"
: "${1:?Pass an output directory for the two Intel HEX images}"
obj=$(CDPATH= cd -- "$OBJ" && pwd)
crisplib=$(CDPATH= cd -- "$CRISPLIB" && pwd)
platform=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
mkdir -p -- "$1"
output=$(CDPATH= cd -- "$1" && pwd)
export ACKDIR="$obj/staging"
ack="$ACKDIR/bin/ack"
mcg="$obj/mach/avr/+mcg/mcg"
as="$obj/mach/avr/+as/as"
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
cd "$work"

compile() {
    source=$1
    name=${source##*/}
    shift
    "$ack" -mem22 -O "$@" -c "$source" -o "$name.em"
    "$mcg" "$name.em" > "$name.s"
    "$as" -u -o "$name.o" "$name.s"
}

# The named surfaces are generated as one large translation unit in CrispLib.
# Retain the six complete published functions needed by the probe. Linking
# the whole generated device catalogue would exceed ATmega328P flash.
for surface in c/core/circuit_api.c bindings/ack/circuit_basic.c; do
    awk '
        /^#include/ { print }
        /^(int|void) clb?(motor(begin|forward|reverse|coast|brake)|delayms)\(/ { keep=1; count++ }
        keep { print }
        /^}/ { keep=0 }
        END { if (count != 6 || keep) exit 1 }
    ' "$crisplib/$surface" > "${surface##*/}"
    compile "${surface##*/}" -ansi -I"$crisplib/include"
done
for source in c/core/gpio.c c/core/l293d_circuit.c c/ports/atmega328p/gpio-circuit.c; do
    compile "$crisplib/$source" -ansi -I"$crisplib/include" -I"$platform/probe-include" \
        -DF_CPU=16000000UL -DCRISP_L293D_PIN_FIRST=2 -DCRISP_L293D_PIN_LAST=19
done
for source in boot console-probe-runtime probe-begin probe-end probe-pascal-entry l293d-probe-runtime; do
    "$as" -u -o "$source.o" "$platform/$source.s"
done
"$as" -u -o libem.o "$platform/../../mach/avr/libem/libem.s"

for program in l293d-probe.p l293d-probe.bas; do
    case $program in
        *.p) compile "$platform/$program" -Rpc-B1; set -- probe-pascal-entry.o; image=ack-pascal ;;
        *) compile "$platform/$program"; set --; image=ack-basic ;;
    esac
    "$ACKDIR/lib/ack/em_led" -a0:2 -a1:2 -a2:2 -a3:8 -b0:0 -b2:0x100 \
        -o "$image.out" boot.o probe-begin.o "$@" "$program.o" l293d-probe-runtime.o \
        console-probe-runtime.o gpio.c.o l293d_circuit.c.o gpio-circuit.c.o \
        circuit_api.c.o circuit_basic.c.o libem.o probe-end.o
    "$ACKDIR/bin/aout2hex" -b 0 -r "$image.out" "$output/$image.hex"
    end_bss=$("$ACKDIR/bin/anm" -n "$image.out" | awk '$NF == "endbss" { print $1 }')
    printf '%s: %d bytes static SRAM (including alignment)\n' "$image" "$((0x$end_bss - 0x100))"
done
