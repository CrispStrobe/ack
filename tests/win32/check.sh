#!/bin/sh
#
# Windows x86 console target check.
#
#   sh tests/win32/check.sh <ackdir> [--wine <wine-command> | --native]
#
# <ackdir> is an ACK staging directory (the one with bin/ack, lib/ack/em_int
# and share/ack/win32 in it).  Every program in tests/win32/programs is built
# twice: for em44, which is run through the EM interpreter here and whose
# output is the reference, and for win32.  If --wine is given, the win32
# images are run under that wine, and with --native they are run directly;
# either way their standard output, standard error and exit status are
# compared with the reference.  --native is what a Windows runner does, so
# the target is qualified on the system it is for and not only under wine.
# Without either flag the check only builds.
#
# A program's arguments, if any, come from programs/<name>.args (one line,
# shell-quoted).

set -e

# Remember where we were, so that a relative wine command still means the same
# thing after the script changes directory.
ORIGPWD=$PWD

usage() {
	echo "usage: $0 <ackdir> [--wine <wine-command> | --native]" >&2
	exit 2
}

[ $# -ge 1 ] || usage
ACKDIR=$1
shift
case "$ACKDIR" in
	/*) ;;
	*) ACKDIR=$(cd "$ACKDIR" && pwd) ;;
esac

WINE=
RUN=
if [ $# -gt 0 ]; then
	case "$1" in
	--native)
		RUN=native
		;;
	--wine)
		[ $# -ge 2 ] || usage
		RUN=wine
		WINE=$2
		shift
		;;
	*)
		usage
		;;
	esac
	shift
	[ $# -eq 0 ] || usage
	case "$WINE" in
		/*) ;;
		*/*) WINE=$ORIGPWD/$WINE ;;
	esac
	# Wine prints its own diagnostics (wineboot, wineusb, ...) on stderr; those
	# are not the program's output, so keep them out of the comparison.
	WINEDEBUG=${WINEDEBUG:--all}
	export WINEDEBUG
fi

ACK=$ACKDIR/bin/ack
INT=$ACKDIR/lib/ack/em_int
HERE=$(cd "$(dirname "$0")" && pwd)
WORK=$HERE/../../.obj/win32-check

for tool in "$ACK" "$INT"; do
	if [ ! -x "$tool" ]; then
		echo "$0: $tool is missing; build +compiler first" >&2
		exit 1
	fi
done

case "$WORK" in
	*/.obj/win32-check) rm -rf "$WORK" ;;
	*) echo "$0: refusing to clean $WORK" >&2; exit 1 ;;
esac
mkdir -p "$WORK/reference" "$WORK/win32"

fail=0

for src in "$HERE"/programs/*.c "$HERE"/programs/*.p "$HERE"/programs/*.mod; do
	name=$(basename "$src")
	name=${name%%.*}
	args=
	if [ -f "$HERE/programs/$name.args" ]; then
		args=$(cat "$HERE/programs/$name.args")
	fi

	# The Pascal compiler leaves a .k file next to wherever it is run, so
	# run it in the work directory.
	cd "$WORK"
	$ACK -mwin32 "$src" -o "$WORK/win32/$name.exe"
	$ACK -mem44 "$src" -o "$WORK/reference/$name.em44"

	# shellcheck disable=SC2086
	eval "\"$INT\" \"$WORK/reference/$name.em44\" $args" \
		> "$WORK/reference/$name.out" 2> "$WORK/reference/$name.err" && status=0 || status=$?
	echo "$status" > "$WORK/reference/$name.status"

	if [ -n "$RUN" ]; then
		# shellcheck disable=SC2086
		if [ "$RUN" = native ]; then
			eval "\"$WORK/win32/$name.exe\" $args" \
				> "$WORK/win32/$name.out" 2> "$WORK/win32/$name.err" && status=0 || status=$?
		else
			eval "\"$WINE\" \"$WORK/win32/$name.exe\" $args" \
				> "$WORK/win32/$name.out" 2> "$WORK/win32/$name.err" && status=0 || status=$?
		fi
		echo "$status" > "$WORK/win32/$name.status"
	fi
done

cd "$WORK"
for f in reference/*.out; do
	name=$(basename "$f" .out)
	if [ -z "$RUN" ]; then
		echo "built $name"
		continue
	fi
	ok=1
	cmp -s "reference/$name.out" "win32/$name.out" || ok=0
	cmp -s "reference/$name.err" "win32/$name.err" || ok=0
	[ "$(cat "reference/$name.status")" = "$(cat "win32/$name.status")" ] || ok=0
	if [ $ok = 1 ]; then
		echo "pass  $name (exit $(cat "win32/$name.status"))"
	else
		echo "FAIL  $name (reference exit $(cat "reference/$name.status"), win32 exit $(cat "win32/$name.status"))"
		diff -u "reference/$name.out" "win32/$name.out" || true
		diff -u "reference/$name.err" "win32/$name.err" || true
		fail=1
	fi
done

[ $fail = 0 ] || exit 1
echo "win32 check: ${RUN:-build} ok"
