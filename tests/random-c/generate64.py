#!/usr/bin/env python3
"""Write a random C program that calculates with long long.

    generate64.py SEED > program.c

It uses only int, short and long long, so the reference can be a 64-bit GCC.
"""
import random
import sys

CONSTANTS = [0, 1, -1, 7, -123456789012, 0x7fffffffff, 5000000000]


class Generator:
    def __init__(self, seed):
        self.rnd = random.Random(seed)
        self.pick = self.rnd.choice

    def expr(self, depth, names):
        k = self.rnd.random()
        if depth == 0 or k < .15:
            return self.pick(names + ["p[1]", "p[i & 3]", "g0", "g[2]", "(L)i",
                                      f"({self.pick(CONSTANTS)}LL)"])

        def sub():
            return self.expr(depth - 1, names)

        if k < .6:
            return f"({sub()} {self.pick(['+', '-', '*', '&', '|', '^'])} {sub()})"
        if k < .7:
            count = self.pick(["(i & 31)", "3", "33", "17", "(i & 63)"])
            return f"({sub()} {self.pick(['<<', '>>'])} {count})"
        if k < .78:
            divisor = self.pick([f"(({sub()} & 1023) + 1)", f"({self.rnd.randint(-99, -2)})"])
            return f"({sub()} {self.pick(['/', '%'])} {divisor})"
        if k < .86:
            return f"({self.pick('-~')}{sub()})"
        if k < .93:
            return f"((L)({self.pick(['int', 'unsigned', 'short'])}){sub()})"
        return (f"({sub()} {self.pick(['<', '>', '==', '>=', '<=', '!='])} {sub()}"
                f" ? {sub()} : {sub()})")

    def program(self, functions=10, loops=4):
        lines = ['#include "output.h"', "typedef long long L;",
                 "static void hex64(L v) { hex((unsigned long)(int)(v >> 32)); "
                 "hex((unsigned long)(int)v); }",
                 "L g0 = -99999999999LL;",
                 "static L g[4] = { 3, -4, 0x123456789aLL, -0x7000000000LL };"]
        for n in range(functions):
            early = self.expr(1, ["a", "b", "t"])
            middle = self.pick(["", "p[i & 3] = t;", f"if (t > a) return {early};", "g0 ^= b;"])
            lines.append(f"L f{n}(int i, L a, L *p, L b) {{ L t = {self.expr(2, ['a', 'b'])}; "
                         f"{middle} return "
                         f"{self.expr(self.rnd.randint(1, 3), ['a', 'b', 't'])}; }}")
        # the optimizers have to keep the way to the test of a first statement
        for n in range(loops):
            body = f"a = {self.expr(2, ['a', 'b'])};"
            loop = self.pick([f"while (i--) {body}", f"for (; i > 0; i--) {body}",
                              f"while (i > 0) {{ {body} i--; }}",
                              f"do {body} while (i-- > 0);"])
            lines.append(f"L w{n}(int i, L a, L *p, L b) {{ {loop} return a; }}")
        lines.append("int main(void) { int k; for (k = 0; k < 3; k++) {")
        for n in range(functions):
            lines.append(f"  hex64(f{n}(k * 7 + {n}, g[k] * {self.rnd.randint(-9, 9)}, g, "
                         f"{self.rnd.randint(-10**12, 10**12)}LL));")
        for n in range(loops):
            lines.append(f"  hex64(w{n}(k * 2, g[k], g, {self.rnd.randint(-10**12, 10**12)}LL));")
        lines.append("  hex64(g0); hex64(g[0]); hex64(g[1]); hex64(g[2]); hex64(g[3]);")
        lines.append("  } end(); return 0; }")
        return "\n".join(lines) + "\n"


if __name__ == "__main__":
    sys.stdout.write(Generator(int(sys.argv[1])).program())
