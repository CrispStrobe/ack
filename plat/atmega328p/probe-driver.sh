#!/bin/sh
# Experimental, opt-in ATmega328P ACK driver prototype.
#
# Stages a temporary ACKDIR overlay from an existing ACK native build plus this
# checkout's platform files, then invokes one ACK driver command to compile and
# link driver-probe.c into an Intel HEX image.  The artifact is replayed in
# avr8js (required) and simavr (when pkg-config libsimavr is available).
#
# Requires OBJ (an ACK build containing x86_64/native tools) and AVR8JS_DIR
# (the directory containing package.json and node_modules/avr8js).
set -eu

: "${OBJ:?Set OBJ to the ACK native build containing the AVR tools and staging}"
: "${AVR8JS_DIR:?Set AVR8JS_DIR to the directory with avr8js installed}"
obj=$(CDPATH= cd -- "$OBJ" && pwd)
platform=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
avr8js=$(CDPATH= cd -- "$AVR8JS_DIR" && pwd)
ack="$obj/staging/bin/ack"
[ -x "$ack" ] || { echo "skip: $ack not found"; exit 77; }
for tool in as mcg; do
    [ -x "$obj/mach/avr/+$tool/$tool" ] || { echo "skip: AVR $tool not found"; exit 77; }
done
[ -d "$avr8js/node_modules/avr8js" ] || { echo "skip: avr8js not installed in $avr8js"; exit 77; }

work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
overlay="$work/ack"
mkdir -p "$overlay/bin" "$overlay/lib/ack/atmega328p" \
    "$overlay/share/ack/descr" "$overlay/share/ack/atmega328p"

# The driver resolves {EM}/lib/ack/<platform>/ and {EM}/share/ack/... from
# ACKDIR.  Reuse the staged host tools and EM22 libraries without installing
# a new platform: symlink the existing tree and add our descriptor/runtime.
for f in "$obj"/staging/bin/*; do
    ln -s "$f" "$overlay/bin/"
done
for f in "$obj"/staging/lib/ack/*; do
    ln -s "$f" "$overlay/lib/ack/"
done
ln -s "$obj/staging/share/ack/include" "$overlay/share/ack/include"
cp "$platform/descr" "$overlay/share/ack/descr/atmega328p"
cp "$obj/staging/share/ack/descr/fe" "$overlay/share/ack/descr/fe"
ln -s "$obj/mach/avr/+as/as" "$overlay/lib/ack/atmega328p/as"
ln -s "$obj/mach/avr/+mcg/mcg" "$overlay/lib/ack/atmega328p/mcg"

# Build only the minimal platform objects used by the prototype descriptor.
as="$obj/mach/avr/+as/as"
for source in boot probe-begin probe-end driver-runtime; do
    "$as" -u -o "$work/$source.o" "$platform/$source.s"
    cp "$work/$source.o" "$overlay/share/ack/atmega328p/$source.o"
done
"$as" -u -o "$work/libem.o" "$platform/../../mach/avr/libem/libem.s"
"$obj/staging/bin/aal" qc "$work/libem.a" "$work/libem.o"
cp "$work/libem.a" "$overlay/share/ack/atmega328p/libem.a"

# One driver command: cpp, cem, opt, be, as, led and cv (.out -> Intel HEX).
cd "$work"
ACKDIR="$overlay" "$overlay/bin/ack" -matmega328p \
    -o "$work/driver-probe.hex" "$platform/driver-probe.c"

node "$platform/replay-driver.mjs" "$work/driver-probe.hex" "$avr8js" AVR 42

if command -v cc >/dev/null 2>&1 && command -v pkg-config >/dev/null 2>&1 && \
    pkg-config --exists simavr libelf 2>/dev/null; then
    if cc -std=c99 -Wall -Wextra -Werror "$platform/simavr-hex.c" \
        $(pkg-config --cflags --libs simavr libelf) -o "$work/simavr-hex" \
        >/dev/null 2>&1; then
        simout=$("$work/simavr-hex" "$work/driver-probe.hex" 42)
        echo "simavr: $simout"
    else
        echo "skip: could not compile the optional simavr HEX check"
    fi
else
    echo "skip: pkg-config simavr/libelf not available"
fi
