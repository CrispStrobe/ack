#!/usr/bin/env python3
"""Where an i51 program spends its cycles (I51-PLAN M3.9).

    emu8051-run -P prof.txt image.ihx
    i51-profile.py --anm <ack prefix>/bin/anm image.out prof.txt [--top 25]

image.out is the same link as image.ihx (ack -c.out). Each code address
is charged to the nearest text symbol at or below it; compiler-local
labels (I<n>_<m>, R<n>, S<n>) are charged to the procedure around them.
"""
import argparse
import bisect
import re
import subprocess


def main():
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--anm", required=True)
    p.add_argument("image")
    p.add_argument("profile")
    p.add_argument("--top", type=int, default=25)
    args = p.parse_args()
    syms = []
    for line in subprocess.run([args.anm, args.image], capture_output=True,
                               text=True, check=True).stdout.splitlines():
        f = line.split()
        if len(f) >= 4 and f[1] == "0" and not re.fullmatch(r"\.?(I\d+_\d+|[RS]\d+)", f[3]) \
                and f[3] != "(NULL)":
            syms.append((int(f[0], 16), f[3]))
    syms.sort()
    addrs = [a for a, _ in syms]
    total, per = 0, {}
    for line in open(args.profile):
        pc, n = line.split()
        pc, n = int(pc, 16), int(n)
        i = bisect.bisect_right(addrs, pc) - 1
        name = syms[i][1] if i >= 0 else "?"
        per[name] = per.get(name, 0) + n
        total += n
    print(f"{total} machine cycles")
    for name, n in sorted(per.items(), key=lambda kv: -kv[1])[:args.top]:
        print(f"{n:10} {100 * n / total:5.1f}%  {name}")


if __name__ == "__main__":
    main()
