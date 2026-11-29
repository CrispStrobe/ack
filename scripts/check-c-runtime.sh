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
        for fixture in cuf64/cuf64 printf/printf-ll; do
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
done
exit "$failed"
