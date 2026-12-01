#!/usr/bin/env bash
# Small link/run matrix for the Pascal and ACK BASIC front ends on the four
# Linux targets. i386 and 68k execute under QEMU; MIPS and PowerPC only link.
set -euo pipefail

cd "$(dirname "$0")/.."
root=$PWD
ack=${ACK:-"$root/.obj/staging/bin/ack"}
ackdir=${ACKDIR:-"$root/.obj/staging"}
case "$ack" in
    /*) ;;
    *) ack="$root/$ack" ;;
esac
out=${OUTPUT:-"$root/.obj/language-matrix"}
mkdir -p "$out"

cat >"$out/smoke.p" <<'PAS'
program smoke(output);
begin
    writeln('ACK Pascal matrix ok')
end.
PAS
cat >"$out/smoke.bas" <<'BAS'
10 PRINT "ACK BASIC matrix ok"
20 END
BAS

for target in linux386 linux68k linuxmips linuxppc; do
    for language in pascal basic; do
        source="$out/smoke.$([ "$language" = pascal ] && echo p || echo bas)"
        binary="$out/$language-$target"
        echo "link $language $target"
        ACKDIR="$ackdir" timeout 60s "$ack" -m"$target" -o "$binary" "$source"
    done
done

for target in linux386 linux68k; do
    case "$target" in
        linux386) emulator=qemu-i386 ;;
        linux68k) emulator=qemu-m68k ;;
    esac
    for language in pascal basic; do
        expected="ACK $([ "$language" = pascal ] && echo Pascal || echo BASIC) matrix ok"
        log="$out/$language-$target.log"
        echo "run $language $target"
        timeout 30s "$emulator" "$out/$language-$target" >"$log"
        if ! grep -qx "$expected" "$log"; then
            cat "$log"
            echo "FAIL: $language $target output" >&2
            exit 1
        fi
    done
done
