#!/bin/sh
# AB expands export dependencies into the file list of each phony target.
# Inspect the generated graph, including the targets used by release builds.
set -eu
graph=${1:?usage: check-build.sh path/to/build.ninja}

defaults=$(ninja -f "$graph" -t query +compiler +all)
if printf '%s\n' "$defaults" | grep -E '/(osxarm64(/|$)|mach/aarch64/)'; then
    echo 'FAIL: default build includes the W5 prototype' >&2
    exit 1
fi
printf '%s\n' "$defaults" | grep '/share/ack/descr/linux386$' >/dev/null || {
    echo 'FAIL: expected a default compiler graph with ordinary targets' >&2
    exit 1
}

explicit=$(ninja -f "$graph" -t query +osxarm64 plat/osxarm64/+all mach/aarch64/+mcg)
for path in share/ack/descr/osxarm64 lib/ack/osxarm64/mcg mach/aarch64/+mcg/mcg; do
    printf '%s\n' "$explicit" | grep -F "/$path" >/dev/null || {
        echo "FAIL: missing explicit W5 output $path" >&2
        exit 1
    }
done
echo 'PASS: W5 requires an explicit build and both prototype targets are available'
