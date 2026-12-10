#!/usr/bin/env python3
"""Fail if a PE image is shorter than its section table says.

The Windows loader refuses such an image as "not a valid Win32 application"
(exec format error); wine runs it anyway, so a wine-only check misses it.
Usage: pe-extent.py image.exe...
"""

import struct
import sys

bad = 0
for path in sys.argv[1:]:
    data = open(path, "rb").read()
    pe = struct.unpack_from("<I", data, 0x3C)[0]
    count = struct.unpack_from("<H", data, pe + 6)[0]
    table = pe + 24 + struct.unpack_from("<H", data, pe + 20)[0]
    end = 0
    for i in range(count):
        rawsize, rawptr = struct.unpack_from("<II", data, table + 40 * i + 16)
        if rawsize:
            end = max(end, rawptr + rawsize)
    if len(data) < end:
        print("%s: %d bytes, but its sections end at %d" % (path, len(data), end))
        bad = 1
sys.exit(bad)
