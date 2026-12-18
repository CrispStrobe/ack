#!/bin/sh

EMULATOR="${EMU6800:-/usr/local/bin/emu6800}"
CPUTYPE="6800"

exec "$EMULATOR" "$CPUTYPE" "$@" /dev/null
