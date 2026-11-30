#!/bin/sh
ACK_WEBKIT_ROOT=/tmp/cowgol-playwright-9524347e1126/webkit-2336/minibrowser-wpe
export WEBKIT_EXEC_PATH="$ACK_WEBKIT_ROOT/bin"
export WEBKIT_INJECTED_BUNDLE_PATH="$ACK_WEBKIT_ROOT/lib"
export LD_LIBRARY_PATH="/tmp/ack-offline-webkit-deps-ce4696/root/usr/lib/x86_64-linux-gnu:$ACK_WEBKIT_ROOT/lib:$ACK_WEBKIT_ROOT/sys/lib"
export WEBKIT_FORCE_COMPLEX_TEXT=1
exec "$ACK_WEBKIT_ROOT/bin/MiniBrowser" "$@"
