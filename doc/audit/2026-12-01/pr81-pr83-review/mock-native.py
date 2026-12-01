#!/usr/bin/env python3
import pathlib, sys
args=sys.argv[1:]
if args[0]=='-mstc12' and args[-1]=='blink.c':
 pathlib.Path(args[args.index('-o')+1]).write_bytes(b'\x01')
 sys.exit(0)
print('controlled unexpected compiler failure',file=sys.stderr)
sys.exit(77)
