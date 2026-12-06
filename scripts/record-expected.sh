#!/bin/sh
# Record tests/m68k4/*.expected from the platform-independent em44 back end.
# Run from the repository root after a native build.
set -eu
ACKDIR=${ACKDIR:-$PWD/.obj/nat/staging}
outdir=$PWD/.obj/nat/m68k4-expected
mkdir -p "$outdir"
for src in tests/m68k4/*.c; do
    name=$(basename "$src" .c)
    ACKDIR=$ACKDIR "$ACKDIR/bin/ack" -O -mem44 -o "$outdir/$name.em" "$src"
    ACKDIR=$ACKDIR "$ACKDIR/lib/ack/em_int" "$outdir/$name.em" \
        > "tests/m68k4/$name.expected"
    echo "recorded tests/m68k4/$name.expected"
done
