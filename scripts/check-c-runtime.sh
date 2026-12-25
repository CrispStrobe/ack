#!/usr/bin/env bash
# Keep hangs and target-specific failures separate while checking both optimizers.
set -euo pipefail

cd "$(dirname "$0")/.."
source_root=$PWD
ack_command=${ACK:-"$source_root/.obj/staging/bin/ack"}
if ! ACK=$(command -v "$ack_command"); then
    echo "ACK compiler is not executable: $ack_command" >&2
    exit 1
fi
if [[ "$ACK" != /* ]]; then
    ACK="$source_root/$ACK"
fi
export ACKDIR=${ACKDIR:-"$(dirname "$(dirname "$ACK")")"}
if [[ "$ACKDIR" != /* ]]; then
    export ACKDIR="$source_root/$ACKDIR"
fi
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
        for fixture in cuf64/cuf64 cuf64/decimal-rounding cuf64/long-number-tokens cuf64/ieee-specials cuf64/strtod-exponent cuf64/strtod-negzero cuf64/scanf-decimal printf/printf-ll printf/float-precision inttypes/inttypes inttypes/conversions inttypes/scanf inttypes/scanf-fields inttypes/printf-fields; do
            name=${fixture##*/}
            binary="$directory/$name"
            echo "Checking $fixture on $platform ($optimization)"
            # ACK retains the object before linking in its working directory.
            if ! (cd "$directory"
                  timeout 60s "$ACK" -m"$platform" -ansi "${flags[@]}" \
                    -o "$binary" "$source_root/tests/$fixture.c") >"$binary.compile.log" 2>&1; then
                cat "$binary.compile.log"
                echo "FAIL: compile $fixture on $platform ($optimization)"
                failed=1
                continue
            fi
            if (cd "$directory" && timeout 30s "$emulator" "$binary") 2>&1 | tee "$binary.run.log"; then
                if [ "$fixture" = inttypes/scanf-fields ] && ! printf '%s\n' \
                    'ACK integer scanf fields: 1324 checks passed' | cmp -s - "$binary.run.log"; then
                    echo "FAIL: unexpected integer scanner output on $platform ($optimization)"
                    failed=1
                    continue
                fi
                if [ "$fixture" = inttypes/printf-fields ] && ! printf '%s\n' \
                    'ACK integer printf fields: 291 checks passed' | cmp -s - "$binary.run.log"; then
                    echo "FAIL: unexpected integer formatter output on $platform ($optimization)"
                    failed=1
                    continue
                fi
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

# MIPS floating conversion patterns are compile-only, but they must exist.
directory="$output/linuxmips/float-conversions"
mkdir -p "$directory"
if ! timeout 60s "$ACK" -mlinuxmips -ansi -c \
        -o "$directory/float-conversions.o" tests/mips/float-conversions.c \
        >"$directory/float-conversions.compile.log" 2>&1; then
    cat "$directory/float-conversions.compile.log"
    echo "FAIL: MIPS double/float conversion patterns"
    failed=1
fi

# These EM controls force the two 8-byte zero-constant patterns added by
# PR #24. Ordinary C 0.0 expressions do not reproduce the missing patterns.
# Both are object-only controls; no MIPS execution is claimed.
for fixture in zero-long zero-double; do
    for optimization in unoptimized optimized; do
        flags=()
        if [ "$optimization" = optimized ]; then
            flags=(-O6)
        fi
        directory="$output/linuxmips/$fixture/$optimization"
        mkdir -p "$directory"
        if ! (cd "$directory"
              timeout 60s "$ACK" -mlinuxmips "${flags[@]}" -c \
                -o "$directory/$fixture.o" "$source_root/tests/mips/$fixture.e") >"$directory/compile.log" 2>&1; then
            cat "$directory/compile.log"
            echo "FAIL: MIPS $fixture ($optimization)"
            failed=1
        fi
    done
done

# Linux stat must agree with the kernel's target-specific struct layout.
for platform in linux386 linux68k; do
    case "$platform" in
        linux386) emulator=qemu-i386 ;;
        linux68k) emulator=qemu-m68k ;;
    esac
    directory="$output/$platform/stat"
    mkdir -p "$directory"
    binary="$directory/stat"
    if ! timeout 60s "$ACK" -m"$platform" -ansi \
            -o "$binary" tests/stat/stat.c >"$binary.compile.log" 2>&1; then
        cat "$binary.compile.log"
        echo "FAIL: compile stat on $platform"
        failed=1
    elif ! rm -f stat.o || ! timeout 30s "$emulator" "$binary" >"$binary.run.log" 2>&1; then
        cat "$binary.run.log"
        echo "FAIL: stat runtime on $platform"
        failed=1
    elif ! grep -qx 'stat ok' "$binary.run.log"; then
        cat "$binary.run.log"
        echo "FAIL: stat output on $platform"
        failed=1
    fi
done

# Linux MIPS/PowerPC stat layouts are compile-only in this gate.
for platform in linuxmips linuxppc; do
    directory="$output/$platform/stat"
    mkdir -p "$directory"
    if ! timeout 60s "$ACK" -m"$platform" -ansi -c \
            -o "$directory/stat.o" tests/stat/stat.c \
            >"$directory/stat.compile.log" 2>&1; then
        cat "$directory/stat.compile.log"
        echo "FAIL: compile stat on $platform"
        failed=1
    fi
done

# Short local string initializers (m68k word/stack regression).
for platform in linux386 linux68k; do
    case "$platform" in
        linux386) emulator=qemu-i386 ;;
        linux68k) emulator=qemu-m68k ;;
    esac
    directory="$output/$platform/string-init"
    mkdir -p "$directory"
    binary="$directory/string-init"
    if ! timeout 60s "$ACK" -m"$platform" -ansi \
            -o "$binary" tests/string/init.c >"$binary.compile.log" 2>&1; then
        cat "$binary.compile.log"
        echo "FAIL: compile string initializer on $platform"
        failed=1
    else
        rm -f init.o
        if ! timeout 30s "$emulator" "$binary" >"$binary.run.log" 2>&1; then
            cat "$binary.run.log"
            echo "FAIL: string initializer runtime on $platform"
            failed=1
        elif ! grep -qx 'string init ok' "$binary.run.log"; then
            cat "$binary.run.log"
            echo "FAIL: string initializer output on $platform"
            failed=1
        fi
    fi
done

# libgen basename/dirname.
for platform in linux386 linux68k; do
    case "$platform" in
        linux386) emulator=qemu-i386 ;;
        linux68k) emulator=qemu-m68k ;;
    esac
    directory="$output/$platform/libgen"
    mkdir -p "$directory"
    binary="$directory/libgen"
    if ! timeout 60s "$ACK" -m"$platform" -ansi \
            -o "$binary" tests/libgen/libgen.c >"$binary.compile.log" 2>&1; then
        cat "$binary.compile.log"
        echo "FAIL: compile libgen on $platform"
        failed=1
    else
        rm -f libgen.o
        if ! timeout 30s "$emulator" "$binary" >"$binary.run.log" 2>&1; then
            cat "$binary.run.log"
            echo "FAIL: libgen runtime on $platform"
            failed=1
        elif ! grep -qx 'libgen ok' "$binary.run.log"; then
            cat "$binary.run.log"
            echo "FAIL: libgen output on $platform"
            failed=1
        fi
    fi
done

# C99 math additions.
for platform in linux386 linux68k; do
    case "$platform" in
        linux386) emulator=qemu-i386 ;;
        linux68k) emulator=qemu-m68k ;;
    esac
    directory="$output/$platform/math"
    mkdir -p "$directory"
    binary="$directory/c99"
    if ! timeout 60s "$ACK" -m"$platform" -ansi \
            -o "$binary" tests/math/c99.c >"$binary.compile.log" 2>&1; then
        cat "$binary.compile.log"
        echo "FAIL: compile C99 math on $platform"
        failed=1
    else
        rm -f c99.o
        if ! timeout 30s "$emulator" "$binary" >"$binary.run.log" 2>&1; then
            cat "$binary.run.log"
            echo "FAIL: C99 math runtime on $platform"
            failed=1
        elif ! grep -qx 'c99math ok' "$binary.run.log"; then
            cat "$binary.run.log"
            echo "FAIL: C99 math output on $platform"
            failed=1
        fi
    fi
done

# A large MIPS frame must be addressable at runtime, not just compile.
directory="$output/linuxmips/large-frame"
mkdir -p "$directory"
binary="$directory/large-frame"
if ! timeout 60s "$ACK" -mlinuxmips -ansi \
        -o "$binary" tests/mips/large-frame.c \
        >"$binary.compile.log" 2>&1; then
    cat "$binary.compile.log"
    echo "FAIL: MIPS large frame"
    failed=1
else
    rm -f large-frame.o
    # GitHub's qemu-mipsel raises SIGBUS even for trivial ACK MIPS binaries.
    # The frame is still compiled here; set ACK_MIPS_RUNTIME=1 on a working
    # qemu host (the release VPS) to execute it as well.
    if command -v qemu-mipsel >/dev/null 2>&1 && [ "${ACK_MIPS_RUNTIME:-0}" = 1 ]; then
        if ! timeout 30s qemu-mipsel "$binary" >"$binary.run.log" 2>&1; then
            cat "$binary.run.log"
            echo "FAIL: MIPS large frame execution"
            failed=1
        elif ! grep -qx 'AZ 1' "$binary.run.log"; then
            cat "$binary.run.log"
            echo "FAIL: MIPS large frame output"
            failed=1
        fi
    fi
fi

# PowerPC NCG large frames use a separate compile path.
directory="$output/linuxppc/large-frame"
mkdir -p "$directory"
if ! timeout 60s "$ACK" -mlinuxppc -ansi -c \
        -o "$directory/large-frame.o" tests/ppc/large-frame.c \
        >"$directory/large-frame.compile.log" 2>&1; then
    cat "$directory/large-frame.compile.log"
    echo "FAIL: PowerPC large frame"
    failed=1
fi

# Linux POSIX headers: termios and dirent must compile on all Linux targets.
for platform in linux386 linux68k linuxmips linuxppc; do
    directory="$output/$platform/posix-headers"
    mkdir -p "$directory"
    if ! timeout 60s "$ACK" -m"$platform" -ansi -c \
            -o "$directory/linux-headers.o" tests/posix/linux-headers.c \
            >"$directory/linux-headers.compile.log" 2>&1; then
        cat "$directory/linux-headers.compile.log"
        echo "FAIL: Linux POSIX headers on $platform"
        failed=1
    fi
done

# Header expressions must also be valid under the real target type model.
# These checks only produce objects, including on the two 16-bit routes.
for platform in linux386 linux68k msdos86 cpm; do
    directory="$output/$platform/headers"
    mkdir -p "$directory"
    if ! (cd "$directory"
          timeout 60s "$ACK" -m"$platform" -ansi -c \
            -o "$directory/limits.o" "$source_root/tests/inttypes/limits.c") >"$directory/limits.compile.log" 2>&1; then
        cat "$directory/limits.compile.log"
        echo "FAIL: integer limit headers on $platform"
        failed=1
    fi
done

# Compile the formatted-I/O fixtures under the actual 16-bit/no-long-long type
# models too. These are object controls, not DOS/CP/M guest execution claims.
for platform in msdos86 cpm; do
    directory="$output/$platform/headers"
    for fixture in scanf-fields printf-fields; do
        if ! (cd "$directory"
              timeout 60s "$ACK" -m"$platform" -ansi -c \
                -o "$directory/$fixture.o" "$source_root/tests/inttypes/$fixture.c") >"$directory/$fixture.compile.log" 2>&1; then
            cat "$directory/$fixture.compile.log"
            echo "FAIL: integer $fixture fixture on $platform"
            failed=1
        fi
    done
done
exit "$failed"
