#!/bin/sh
# archive.sh AS AAL ARCHIVE: build libem.a from libem.s, one member for each
# "! member" line, for the probes that run without the installed library.
set -eu

as=$1 aal=$2 archive=$3
source=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)/libem.s
parts=$(mktemp -d)
trap 'rm -rf -- "$parts"' EXIT

set --
for member in $(awk '/^! member /{ print $3 }' "$source"); do
    awk -v name="$member" '/^! member /{ on = ($3 == name) } on' \
        "$source" > "$parts/$member.s"
    "$as" -u -o "$parts/$member.o" "$parts/$member.s"
    set -- "$@" "$parts/$member.o"
done
rm -f "$archive"
"$aal" qc "$archive" "$@"
