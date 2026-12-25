#!/bin/sh
# ci-apt.sh PACKAGE ... : install packages on a CI runner.
# A mirror that does not answer has stopped a job until its time limit. Give up
# after a few minutes and try again.
set -u

try() {
	sudo dpkg --configure -a &&
	sudo timeout -k 10 120 apt-get -o Acquire::Retries=3 \
	    -o Acquire::http::Timeout=20 -o Acquire::https::Timeout=20 update &&
	sudo timeout -k 10 480 apt-get -o Acquire::Retries=3 \
	    -o Acquire::http::Timeout=20 -o Acquire::https::Timeout=20 \
	    -o DPkg::Lock::Timeout=60 install -y --no-install-recommends "$@"
}

for attempt in 1 2 3; do
	try "$@" && exit 0
	echo "ci-apt.sh: attempt $attempt failed" >&2
	sleep 10
done
exit 1
