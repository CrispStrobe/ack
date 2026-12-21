#!/bin/sh
# Experimental, opt-in ATmega328P ACK driver prototype.
#
# Stages a temporary ACKDIR overlay from an existing ACK native build plus this
# checkout's platform files, then invokes one ACK driver command to compile and
# link driver-probe.c into an Intel HEX image.  The artifact is replayed in
# avr8js (required) and simavr (when pkg-config libsimavr is available).
#
# Requires OBJ (an ACK build layout with staging/, mach/avr and util/led) and
# AVR8JS_DIR (the directory containing package.json and node_modules/avr8js).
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
# -t keeps driver-probe.out so the replay can resolve the boot terminal label.
cd "$work"
ACKDIR="$overlay" "$overlay/bin/ack" -matmega328p -t \
    -o "$work/driver-probe.hex" "$platform/driver-probe.c"
out="$work/driver-probe.out"
if [ ! -f "$out" ]; then
    out=$(find "$work" -maxdepth 1 -name '*.out' -print | head -1)
fi
terminal_hex=$("$obj/staging/bin/anm" -n "$out" |
    awk '$NF == "avr_terminal" { print $1; exit }')
[ -n "$terminal_hex" ] || { echo "FAIL: avr_terminal symbol not found"; exit 1; }
terminal_dec=$((0x$terminal_hex))

# The fixture's initialized word must start at begdata (0x0100) and its zero
# word must lie inside the boot-cleared bss range; the boot itself writes no
# SRAM exit word, so the replay reads main's return word from r24:r25.
symbols=$("$obj/staging/bin/anm" -n "$out")
symbol_hex() {
    printf '%s\n' "$symbols" |
        awk -v name="$1" '$NF == name { print $1; exit }'
}
probe_word_hex=$(symbol_hex probe_word)
probe_bss_hex=$(symbol_hex probe_bss)
begdata_hex=$(symbol_hex begdata)
begbss_hex=$(symbol_hex begbss)
endbss_hex=$(symbol_hex endbss)
for value in "$probe_word_hex" "$probe_bss_hex" "$begdata_hex" "$begbss_hex" "$endbss_hex"; do
    [ -n "$value" ] || { echo "FAIL: driver symbols missing"; exit 1; }
done
if [ "$probe_word_hex" != "$begdata_hex" ] || \
    [ $((0x$probe_bss_hex)) -lt $((0x$begbss_hex)) ] || \
    [ $((0x$probe_bss_hex)) -ge $((0x$endbss_hex)) ]; then
    echo "FAIL: fixture data/bss are outside the boot copy/clear ranges"
    exit 1
fi
echo "driver symbols: probe_word/begdata=0x$probe_word_hex probe_bss=0x$probe_bss_hex bss=0x$begbss_hex..0x$endbss_hex"

node "$platform/replay-driver.mjs" "$work/driver-probe.hex" "$avr8js" \
    "$terminal_dec" AVR 42

# Negative controls: wrong completion PC, wrong exit word and wrong UART
# output must each be refused.
if node "$platform/replay-driver.mjs" "$work/driver-probe.hex" "$avr8js" \
    "$((terminal_dec + 2))" AVR 42 >/dev/null 2>&1; then
    echo "FAIL: avr8js accepted a wrong terminal PC"; exit 1
fi
if node "$platform/replay-driver.mjs" "$work/driver-probe.hex" "$avr8js" \
    "$terminal_dec" AVR 43 >/dev/null 2>&1; then
    echo "FAIL: avr8js accepted a wrong exit word"; exit 1
fi
if node "$platform/replay-driver.mjs" "$work/driver-probe.hex" "$avr8js" \
    "$terminal_dec" XVR 42 >/dev/null 2>&1; then
    echo "FAIL: avr8js accepted wrong UART output"; exit 1
fi
echo "PASS: avr8js replay refused wrong terminal PC, exit word and UART output"

# An installed simavr that fails to build or replay is a failure; skip only
# when the compiler or simavr/libelf dependencies are genuinely absent.
if ! command -v cc >/dev/null 2>&1 || ! command -v pkg-config >/dev/null 2>&1 || \
    ! pkg-config --exists simavr libelf 2>/dev/null; then
    echo "skip: cc, pkg-config or simavr/libelf not available"
else
    if ! cc -std=c99 -Wall -Wextra -Werror "$platform/simavr-hex.c" \
        $(pkg-config --cflags --libs simavr libelf) -o "$work/simavr-hex"; then
        echo "FAIL: could not build the simavr HEX check"; exit 1
    fi
    simout=$("$work/simavr-hex" "$work/driver-probe.hex" \
        "$terminal_dec" AVR 42)
    echo "simavr: $simout"
    if "$work/simavr-hex" "$work/driver-probe.hex" \
        "$terminal_dec" AVR 43 >/dev/null 2>&1; then
        echo "FAIL: simavr accepted a wrong exit word"; exit 1
    fi
    if "$work/simavr-hex" "$work/driver-probe.hex" \
        "$terminal_dec" XVR 42 >/dev/null 2>&1; then
        echo "FAIL: simavr accepted wrong UART output"; exit 1
    fi
    if "$work/simavr-hex" "$work/driver-probe.hex" \
        "$((terminal_dec + 2))" AVR 42 >/dev/null 2>&1; then
        echo "FAIL: simavr accepted a wrong terminal PC"; exit 1
    fi
    echo "PASS: simavr replay refused wrong terminal PC, exit word and UART output"
fi
