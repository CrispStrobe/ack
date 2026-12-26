#!/usr/bin/env python3
"""Write a random C program that calls functions with many kinds of arguments.

    generate-calls.py SEED

Integers, characters, pointers, floating point numbers and structures, also to a
function with a variable number of arguments. The arguments have no side
effects, since their order is not defined. Every callee mixes all of its
arguments into a hash, which is the output. Signed arithmetic wraps around:
compile the reference with -fwrapv.
"""
import random
import sys

TYPES = ["int", "unsigned", "char", "short", "int*", "double", "float", "S"]
MIX = {
    "int*": "mix(*p{0});",
    "double": "mix((unsigned)(int)(p{0}*4));",
    "float": "mix((unsigned)(int)(p{0}*4));",
    "S": "mix(p{0}.a); mix(p{0}.b);",
}
FUNCTIONS, CALLERS = 9, 14
NAMES = ["x", "y", "z", "c", "g1", "g2", "l0", "l1", "ga[2]", "ga[x&7]", "q[1]",
         "vol", "w[1]", "*q"]
NUMBERS = [0, 1, 2, -1, -5, 10, 200, 255, 256, 1000, -1000, 70000, 123456789]
POINTERS = ["&ga[3]", "&l0", "&l1", "q", "&w[2]", "&g2", "w", "&t.a"]
FLOATS = ["d", "gd", "1.5", "(d+gd)", "-3.25", "d*2.0", "(double)(c)"]

HEAD = """#include <stdio.h>
#include <stdarg.h>
typedef struct { int a, b; } S;
unsigned h = 1;
int g1 = 5, g2 = -7, ga[8] = {1, 2, 3, 4, 5, 6, 7, 8};
double gd = 2.5;
S gs = {3, 4};
volatile int vol = 1;
void mix(unsigned x) { h = h * 33u + x; }
void overlap(int *a, int *b, unsigned short u, int old, double d, float f, double again)
{
  int before = *a;
  *b = (int)u;
  mix(before); mix(*a); mix(old); mix((unsigned char)old);
  mix((unsigned)(int)(d*4)); mix((unsigned)(int)(f*4)); mix((unsigned)(int)(again*4));
}
int many(int n, ...)
{
  va_list l; int s = n;
  va_start(l, n);
  while (n--) s = s * 3 + va_arg(l, int);
  va_end(l);
  mix(s);
  return s & 1023;
}"""


class Program:
    def __init__(self, seed):
        self.random = random.Random(seed)
        self.functions = []

    def integer(self, depth=0):
        kind = self.random.random()
        if depth > 2 or kind < .35:
            if self.random.random() < .55:
                return self.random.choice(NAMES)
            return str(self.random.choice(NUMBERS))
        a, b = self.integer(depth + 1), self.integer(depth + 1)
        if kind < .8:
            return f"({a} {self.random.choice('+-*&|^')} {b})"
        if kind < .87:
            return f"(int)((unsigned)({a})>>{self.random.randint(1, 9)})"
        if kind < .93:
            return f"({a} > {b})"
        return f"({a} ? {b} : {self.integer(depth + 1)})"

    def argument(self, kind):
        if kind == "int*":
            return self.random.choice(POINTERS)
        if kind in ("double", "float"):
            return self.random.choice(FLOATS)
        if kind == "S":
            return self.random.choice(["gs", "t"])
        return self.integer()

    def call(self):
        if self.random.random() < .25:
            n = self.random.randint(1, 8)
            return f"many({n}, " + ", ".join(f"(int)({self.integer()})" for _ in range(n)) + ")"
        number = self.random.randrange(FUNCTIONS)
        return f"f{number}(" + ", ".join(self.argument(t) for t in self.functions[number]) + ")"

    def statement(self):
        kind = self.random.random()
        if kind < .5:
            return f"{self.random.choice(['z', 'l0', 'l1'])} = {self.call()};"
        if kind < .7:
            return f"if ({self.integer()}) {self.call()}; else mix({self.integer()});"
        if kind < .85:
            return f"for (i = 0; i < 3; i++) l0 += {self.call()};"
        return f"mix({self.call()} + z);"

    def write(self):
        lines = [HEAD]
        for i in range(FUNCTIONS):
            types = [self.random.choice(TYPES) for _ in range(self.random.randint(1, 7))]
            self.functions.append(types)
            body = " ".join(MIX.get(t, "mix((unsigned)p{0});").format(k)
                            for k, t in enumerate(types))
            lines.append(f"int f{i}({', '.join(f'{t} p{k}' for k, t in enumerate(types))})\n"
                         f"{{ {body} return (int)(h & {self.random.choice([15, 255, 4095])}); }}")
        for i in range(CALLERS):
            lines.append(f"int t{i}(int x, int y, int *q, double d)\n{{\n"
                         "  int z = x*3, l0 = y, l1 = x^y, w[3], i; char c = (char)(x&63); S t;\n"
                         "  t.a = x; t.b = y; w[0] = x; w[1] = y; w[2] = 7;")
            lines += ["  " + self.statement() for _ in range(self.random.randint(3, 7))]
            lines.append("  mix(z); mix(l0); mix(l1);\n  return z;\n}")
        lines.append("int main(void)\n{\n  int i;\n  for (i = 0; i < 5; i++) {")
        lines += [f'    t{i}(i*7-3, 100-i*i*9, &ga[i], i*0.5-1.0); printf("%u\\n", h);'
                  for i in range(CALLERS)]
        # Draw after the other calls so existing seed sequences stay stable.
        for pointer in ("&g1", "&g2"):
            edge = self.random.choice([0, 127, 255, 32767, 32768, 65535])
            d = self.random.choice(["gd", "-3.25", "0.5"])
            lines.append(f"    overlap(&g1, {pointer}, {edge}, g1, {d}, (float)gd, {d});")
        lines.append('    printf("%u\\n", h);')
        lines.append("  }\n  return 0;\n}")
        return "\n".join(lines)


print(Program(int(sys.argv[1])).write())
