#!/bin/sh
# Test the installed ATmega328P C platform from an extracted copy of the SDK.
#
# Packs the platform and the tools it needs from ACKDIR, extracts them in a
# new directory, and compiles there with nothing but `ack -matmega328p`. Runs
# the images in avr8js, and in simavr when its development files are present.
#
#   make plat/atmega328p/+all
#   ACKDIR=.obj/staging AVR8JS_DIR=.obj/avrjs sh tests/atmega328p/run-sdk.sh
set -eu

here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
root=$(CDPATH= cd -- "$here/../.." && pwd)
platform="$root/plat/atmega328p"
staging=${ACKDIR:-$root/.obj/staging}
avr8js=${AVR8JS_DIR:-$root/.obj/avrjs}
[ -f "$staging/share/ack/atmega328p/libc.a" ] || {
    echo "skip: atmega328p is not installed in $staging"; exit 77; }
[ -d "$avr8js/node_modules/avr8js" ] || {
    echo "skip: avr8js not installed in $avr8js"; exit 77; }

work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
fail() { echo "FAIL: $*"; exit 1; }

(cd "$staging" && tar cf "$work/sdk.tar" bin/ack bin/aout2hex bin/anm bin/aal \
    lib/ack/cpp.ansi lib/ack/em_cemcom.ansi lib/ack/em_opt lib/ack/em_opt2 \
    lib/ack/em_led lib/ack/atmega328p share/ack/descr/fe \
    share/ack/descr/atmega328p share/ack/include share/ack/atmega328p)
mkdir "$work/sdk"
tar xf "$work/sdk.tar" -C "$work/sdk"
export ACKDIR="$work/sdk"
PATH="$work/sdk/bin:$PATH"
cd "$work"

simavr=
if command -v cc >/dev/null 2>&1 && command -v pkg-config >/dev/null 2>&1 && \
    pkg-config --exists simavr libelf 2>/dev/null; then
    cc -std=c99 -Wall -Wextra -Werror "$platform/simavr-hex.c" \
        $(pkg-config --cflags --libs simavr libelf) -o simavr-hex || \
        fail "could not build the simavr HEX check"
    simavr=./simavr-hex
fi

symbol() {
    anm "$1.out" | awk -v name="$2" '$NF == name { print $1; exit }'
}

# build NAME [OPTION...]: compile and link, then report the static SRAM.
build() {
    name=$1; shift
    ack -matmega328p "$@" -t -o "$name.hex" "$here/$name.c"
    [ -f "$name.out" ] || fail "ACK did not keep $name.out"
    terminal=$((0x$(symbol "$name" avr_terminal)))
    sram=$((0x$(symbol "$name" endbss) - 0x100))
}

# replay NAME UART EXIT
replay() {
    node "$platform/replay-driver.mjs" "$1.hex" "$avr8js" "$terminal" "$2" "$3"
    echo "$1: $sram bytes static SRAM"
    if [ -n "$simavr" ]; then
        echo "simavr: $($simavr "$1.hex" "$terminal" "$2" "$3")"
    fi
}

console='sram -123 40000 12345678
00042|ab  |z
bye'
build console -O
replay console "$console" 42
if node "$platform/replay-driver.mjs" console.hex "$avr8js" "$terminal" \
    "$console" 41 >/dev/null 2>&1; then
    fail "the replay accepted a wrong exit status"
fi
build exit -O
replay exit exit 9
build minimal -O
replay minimal "" 42
build board -O
replay board "ACK self-test
memory: ok
int: ok
long: ok
struct: ok
calls: ok
qsort: ok
longjmp: ok
7 passed, 0 failed" 42
for level in 0 1; do
    build saved -O$level
    replay saved "230 11 16 1941885 281" 42
done

# Every libc member must link against this SDK alone.
mkdir members
(cd members && aal x "$ACKDIR/share/ack/atmega328p/libc.a")
ack -matmega328p -c.o -o minimal.o "$here/minimal.c"
if ! ack -matmega328p -t -.c -o all.out minimal.o members/*.o >all.log 2>&1; then
    cat all.log; fail "libc.a needs symbols that the SDK does not have"
fi
echo "PASS: $(ls members | wc -l | tr -d ' ') libc members link without other symbols"

# Outside the bounded library, a program must fail to link and not misbehave.
printf 'extern void *malloc(unsigned);\nint main(void) { return malloc(2) != 0; }\n' > heap.c
if ack -matmega328p -o heap.hex heap.c >heap.log 2>&1; then
    fail "a program that needs malloc linked"
fi
grep -q malloc heap.log || { cat heap.log; fail "the link error does not name malloc"; }
echo "PASS: malloc is reported as undefined"

[ -n "$simavr" ] || echo "skip: cc, pkg-config or simavr/libelf not available"
echo "PASS: extracted ATmega328P SDK"
