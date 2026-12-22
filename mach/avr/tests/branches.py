#!/usr/bin/env python3
"""branches.py SIZE... > branches.c

Functions with a branch over, a branch back and a jump over SIZE statements,
to put branch distances on both sides of what brcc (128 bytes) and rjmp and
rcall (4 KB) reach.  main returns 42, or the number of the function that has a
wrong result.
"""

import random
import sys


def main(argv):
    rnd = random.Random(328)
    memory = [rnd.randrange(256) for _ in range(1024)]
    out = [
        "volatile unsigned char m[1024] = { %s };" % ", ".join(map(str, memory)),
        "volatile int zero = 0;",
    ]
    tests = []
    serial = 0
    for size in map(int, argv[1:]):
        # The places in m differ, so that mcg finds nothing to share.
        once, loop = (rnd.sample(range(1024), size) for _ in range(2))
        first, second = (
            "".join(
                " s ^= m[%d];%s"
                % (a, " s += %d;" % (i % 251) if i % 8 == 1 else "")
                for i, a in enumerate(places)
            )
            for places in (once, loop)
        )

        def run(s, places):
            for i, a in enumerate(places):
                s ^= memory[a]
                if i % 8 == 1:
                    s = (s + i % 251) & 255
            return s

        serial += 1
        out.append(
            "unsigned char f%d(register unsigned char s, int skip, int n) {"
            " if (!skip) {%s }"
            " else s += 3;"
            " if (n) goto end;"
            " do { s++; if (skip) break;%s } while (--n > 0 || n == -1);"
            " end: return s; }" % (serial, first, second)
        )
        for s in (5, 200):
            for skip in (0, 1):
                for n in (0, 1):
                    r = s
                    r = (r + 3) & 255 if skip else run(r, once)
                    k = n
                    while not n:
                        r = (r + 1) & 255
                        if skip:
                            break
                        r = run(r, loop)
                        k -= 1
                        if not (k > 0 or k == -1):
                            break
                    tests.append((serial, s, skip, n, r))
    out.append("int main(void) {")
    for serial, s, skip, n, r in tests:
        out.append(
            " if (f%d(%d, zero + %d, zero + %d) != %d) return %d;"
            % (serial, s, skip, n, r, serial if serial < 42 else serial + 1)
        )
    out.append(" return 42; }")
    print("\n".join(out))


if __name__ == "__main__":
    main(sys.argv)
