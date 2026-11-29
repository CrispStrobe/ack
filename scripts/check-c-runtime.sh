#!/usr/bin/env bash
# Keep hangs and target-specific failures separate while checking both optimizers.
set -euo pipefail

cd "$(dirname "$0")/.."
ACK=${ACK:-"$PWD/.obj/staging/bin/ack"}
export ACKDIR=${ACKDIR:-"$(dirname "$(dirname "$ACK")")"}
output="$PWD/.obj/c-runtime"
failed=0

for platform in linux386 linux68k; do
    case "$platform" in
        linux386) emulator=qemu-i386 ;;
        linux68k) emulator=qemu-m68k ;;
    esac
    for optimization in unoptimized optimized; do
        flags=()
        if [ "$optimization" = optimized ]; then
            flags=(-O6)
        fi
        directory="$output/$platform/$optimization"
        mkdir -p "$directory"
        for fixture in cuf64/cuf64 cuf64/decimal-rounding printf/printf-ll inttypes/inttypes inttypes/conversions inttypes/scanf; do
            name=${fixture##*/}
            binary="$directory/$name"
            echo "Checking $fixture on $platform ($optimization)"
            if ! timeout 60s "$ACK" -m"$platform" -ansi "${flags[@]}" \
                    -o "$binary" "tests/$fixture.c" >"$binary.compile.log" 2>&1; then
                cat "$binary.compile.log"
                echo "FAIL: compile $fixture on $platform ($optimization)"
                failed=1
                continue
            fi
            if timeout 30s "$emulator" "$binary" 2>&1 | tee "$binary.run.log"; then
                echo "PASS: $fixture on $platform ($optimization)"
            else
                echo "FAIL: execution or timeout for $fixture on $platform ($optimization)"
                failed=1
            fi
        done
    done
    if ! python3 tests/err/check.py --ack "$ACK" --platform "$platform" --runner "$emulator"; then
        echo "FAIL: err/warn regression on $platform"
        failed=1
    fi
done

# Header expressions must also be valid under the real target type model.
# These checks only produce objects, including on the two 16-bit routes.
for platform in linux386 linux68k msdos86 cpm; do
    directory="$output/$platform/headers"
    mkdir -p "$directory"
    if ! timeout 60s "$ACK" -m"$platform" -ansi -c \
            -o "$directory/limits.o" tests/inttypes/limits.c >"$directory/limits.compile.log" 2>&1; then
        cat "$directory/limits.compile.log"
        echo "FAIL: integer limit headers on $platform"
        failed=1
    fi
done
exit "$failed"
