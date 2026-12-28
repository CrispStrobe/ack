#!/bin/sh
#
# Windows x86 console target check.
#
#   sh tests/win32/check.sh <ackdir> [--wine <wine-command> | --native]
#
# <ackdir> is an ACK staging directory (the one with bin/ack, lib/ack/em_int
# and share/ack/win32 in it).  Every program in tests/win32/programs is built
# twice: for em44, which is run through the EM interpreter here and whose
# output is the reference, and for win32. Target-only C programs use the
# recorded reference at both -O0 and -O1. With --wine the PE images run
# under Wine, and with --native they run directly;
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
# The driver finds its descriptions and libraries through ACKDIR; an
# installed or staged tree is not where it was built to look.
export ACKDIR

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
if [ -x "$ACKDIR/bin/ack.exe" ]; then
	ACK=$ACKDIR/bin/ack.exe
fi
INT=$ACKDIR/lib/ack/em_int
HERE=$(cd "$(dirname "$0")" && pwd)
WORK=$HERE/../../.obj/win32-check

EXPECTED=$HERE/expected

# em_int is a POSIX host tool and is not built on Windows.  Without it the
# checked-in expected/ results (recorded from em_int on em44) are the
# reference; with it, the em44 run must still reproduce them.
if [ ! -x "$ACK" ]; then
	echo "$0: $ACK is missing; build +compiler first" >&2
	exit 1
fi
if [ ! -x "$INT" ]; then
	if [ ! -d "$EXPECTED" ]; then
		echo "$0: $INT is missing; build +em-interpreter first" >&2
		exit 1
	fi
	echo "$INT is not built: using the recorded results in $EXPECTED"
	INT=
fi

case "$WORK" in
	*/.obj/win32-check) rm -rf "$WORK" ;;
	*) echo "$0: refusing to clean $WORK" >&2; exit 1 ;;
esac
mkdir -p "$WORK/reference" "$WORK/win32"

fail=0

build_and_run() {
	src=$1
	name=$2
	baseline=$3
	reference_kind=$4
	shift 4
	args=
	if [ -f "${src%.*}.args" ]; then
		args=$(cat "${src%.*}.args")
	fi

	# The Pascal compiler leaves a .k file next to wherever it is run, so
	# run it in the work directory.
	cd "$WORK"
	"$ACK" -mwin32 "$@" "$src" -o "$WORK/win32/$name.exe"
	if [ ! -f "$EXPECTED/$baseline.out" ]; then
		echo "FAIL  $name: no recorded result in $EXPECTED" >&2
		fail=1
	fi
	if [ -n "$INT" ] && [ "$reference_kind" = em44 ]; then
		"$ACK" -mem44 "$src" -o "$WORK/reference/$name.em44"

		# shellcheck disable=SC2086
		eval "\"$INT\" \"$WORK/reference/$name.em44\" $args" \
			> "$WORK/reference/$name.out" 2> "$WORK/reference/$name.err" < /dev/null && status=0 || status=$?
		echo "$status" > "$WORK/reference/$name.status"
	else
		cp "$EXPECTED/$baseline.out" "$WORK/reference/$name.out"
		if [ -f "$EXPECTED/$baseline.err" ]; then
			cp "$EXPECTED/$baseline.err" "$WORK/reference/$name.err"
		else
			: > "$WORK/reference/$name.err"
		fi
		if [ -f "$EXPECTED/$baseline.status" ]; then
			cp "$EXPECTED/$baseline.status" "$WORK/reference/$name.status"
		else
			echo 0 > "$WORK/reference/$name.status"
		fi
	fi

	if [ -n "$RUN" ]; then
		# shellcheck disable=SC2086
		if [ "$RUN" = native ]; then
			eval "\"$WORK/win32/$name.exe\" $args" \
				> "$WORK/win32/$name.out" 2> "$WORK/win32/$name.err" < /dev/null && status=0 || status=$?
		else
			eval "\"$WINE\" \"$WORK/win32/$name.exe\" $args" \
				> "$WORK/win32/$name.out" 2> "$WORK/win32/$name.err" < /dev/null && status=0 || status=$?
		fi
		echo "$status" > "$WORK/win32/$name.status"
	fi
}

for src in "$HERE"/programs/*.c "$HERE"/programs/*.p "$HERE"/programs/*.mod; do
	name=$(basename "$src")
	name=${name%%.*}
	build_and_run "$src" "$name" "$name" em44
done

for src in "$HERE"/target-only/*.c; do
	stem=$(basename "$src" .c)
	build_and_run "$src" "$stem-O0" "$stem" recorded -O0
	build_and_run "$src" "$stem-O1" "$stem" recorded -O1
done

# Check section extents and unbound imports even on hosts without Wine.
"${PYTHON:-python3}" "$HERE/pe-extent.py" "$WORK"/win32/*.exe || fail=1

cd "$WORK"
for f in reference/*.out; do
	name=$(basename "$f" .out)
	# An em_int reference must agree with the recorded one that a Windows
	# runner (which has no em_int) compares against.
	if [ -n "$INT" ] && [ -f "$EXPECTED/$name.out" ]; then
		want_err=/dev/null
		[ -f "$EXPECTED/$name.err" ] && want_err=$EXPECTED/$name.err
		want_status=0
		[ -f "$EXPECTED/$name.status" ] && want_status=$(cat "$EXPECTED/$name.status")
		if ! cmp -s "reference/$name.out" "$EXPECTED/$name.out" ||
				! cmp -s "reference/$name.err" "$want_err" ||
				[ "$(cat "reference/$name.status")" != "$want_status" ]; then
			echo "FAIL  $name: em44 reference differs from $EXPECTED"
			diff -u "$EXPECTED/$name.out" "reference/$name.out" || true
			fail=1
		fi
	fi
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
