#!/usr/bin/env python3
"""Host runner for plat/z80native images.

Emulates the bench memory map (32 KB ROM at 0x0000, 32 KB RAM at 0x8000) and
its one I/O port, port 0, on a real Z80 core: the `z80` Python package's
Z80Machine, the same core scripts/z80bench-parity.py uses for its ack-z80
column.  plat/z80bench/emu cannot run these images: its 8080 core treats the
0xDD/0xED/0xFD prefixes (IX/IY/ED), DJNZ and JR as undefined no-ops.

    z80native-run.py [-t] [-q] [-i byte] [-n budget] image.bin

By default each byte written to port 0 is copied to stdout, which is what the
plat test suite reads.  With -t, each write is printed as "OUT 00 xx" instead.
Reads of port 0 return the -i byte (default 0).  The run ends when the CPU
executes HALT (exit 0), or after the T-state budget is spent (exit 2).
Writes to ROM are ignored, as on the hardware.

The number of T-states executed is printed to stderr as "cycles <n>".
"""

import argparse
import sys

import z80

ROM_SIZE = 0x8000


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("-t", action="store_true", help="trace port writes")
    parser.add_argument("-q", "--quiet", action="store_true", help="omit the cycle summary")
    parser.add_argument("-i", type=lambda s: int(s, 0), default=0,
                        help="byte returned by port 0 reads")
    parser.add_argument("-n", type=lambda s: int(s, 0), default=100_000_000,
                        help="T-state budget (default 100M)")
    parser.add_argument("image")
    args = parser.parse_args()

    image = open(args.image, "rb").read()
    machine = z80.Z80Machine()
    machine.set_memory_block(0, image[:ROM_SIZE])

    def on_output(addr, value):
        if addr & 0xFF == 0:
            if args.t:
                print("OUT 00 %02x" % value, flush=True)
            else:
                sys.stdout.write(chr(value))
                sys.stdout.flush()

    def on_write(addr, value):
        # ROM is read-only on the bench; do not let the core alter the image.
        return addr >= ROM_SIZE

    machine.set_output_callback(on_output)
    machine.set_write_callback(on_write)
    machine.set_input_callback(
        lambda addr: args.i if (addr & 0xFF) == 0 else 0xFF)

    chunk = 500_000_000
    cycles = 0
    machine.ticks_to_stop = chunk
    while not machine.halted:
        if args.n is not None and cycles > args.n:
            print("@@TIMEDOUT after %d cycles" % cycles, file=sys.stderr)
            return 2
        machine.run()
        if machine.ticks_to_stop == 0:
            cycles += chunk
            machine.ticks_to_stop = chunk
    cycles += chunk - machine.ticks_to_stop

    if not args.quiet:
        print("cycles %d" % cycles, file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
