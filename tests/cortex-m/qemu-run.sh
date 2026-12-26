#!/bin/sh
# Run a program of a Cortex-M platform in QEMU: qemu-run.sh MACHINE IMAGE
# (microbit for microbit1, mps2-an385 for mps2an385). QEMU stops at an address
# without the Thumb bit, as the processor does; the Pico simulator does not.
# It writes the output of the program to stderr.
exec qemu-system-arm -M "$1" -display none -monitor none -serial none \
	-semihosting-config enable=on,target=native -kernel "$2" 2>&1
