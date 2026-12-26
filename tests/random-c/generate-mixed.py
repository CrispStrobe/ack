#!/usr/bin/env python3
"""Write a random C program with conversions between all types of numbers,
setjmp() and longjmp(), switches, nested loops and structs:
generate-mixed.py SEED [32]. With 32 there is no long long in it.

Nothing in it depends on what C leaves open. A number that becomes an integer
fits in it. Sums and products of floating point numbers are exact, so that it
does not matter how precisely they are calculated; only conversions round. What
changes between setjmp() and longjmp() is volatile.
"""
import random
import sys

R = random.Random(int(sys.argv[1]))
pick = R.choice

INTS = {
    "signed char": 8, "unsigned char": 8, "short": 16, "unsigned short": 16,
    "int": 32, "unsigned": 32, "long long": 64, "unsigned long long": 64,
}
SHORT = sys.argv[2:] == ["32"]
if SHORT:
    del INTS["long long"], INTS["unsigned long long"]
TYPES = [*INTS, "float", "double"]
EDGES = {
    8: ["0", "1", "127", "(-128)", "200"],
    16: ["0", "255", "256", "32767", "(-32768)", "65535"],
    32: ["0", "1", "(-1)", "65536", "2147483647", "(-2147483647-1)", "0x80000001u", "16777217"],
    64: ["0", "(-1)", "4294967296LL", "(-4294967296LL)", "9223372036854775807LL",
         "(-9223372036854775807LL-1)", "0x8000000000000001ULL", "9007199254740993LL",
         "1152921573326323713LL"],
}
if SHORT:
    EDGES[64] = EDGES[32]
COMPARE = ["<", ">", "<=", ">=", "==", "!="]


def names(s, wanted):
    return [n for n, t in s.items() if wanted(t)]


def integer(s, depth):
    """An integer of any type. s: the variables and their types."""
    have = names(s, lambda t: t in INTS)
    k = R.randrange(14) if depth > 0 else R.randrange(3)
    if k < 2 and have:
        return pick(have)
    if k < 3:
        return pick(EDGES[pick([8, 16, 32, 32, 64])]) if R.random() < .5 else f"({R.randrange(-99, 100)})"
    a = integer(s, depth - 1)
    if k == 3:
        return f"(({pick(list(INTS))}){a})"
    if k == 4:
        return whole(s, depth - 1)
    b = integer(s, depth - 1)
    if k == 5:
        return f"({a} {pick(['/', '%'])} (({b} & 15) + 1))"
    if k == 6:
        return f"({a} {pick(['<<', '>>'])} ({b} & 15))"
    if k == 7:
        return f"({a} {pick(COMPARE)} {b})"
    if k == 8:
        return f"({real(s, depth - 1)} {pick(COMPARE)} {real(s, depth - 1)})"
    if k == 9:
        return f"({a} ? {b} : {integer(s, depth - 1)})"
    if k == 10:
        return f"({pick(['-', '~', '!'])}{a})"
    return f"({a} {pick(['+', '-', '*', '&', '|', '^'])} {b})"


def real(s, depth):
    """A small floating point number that is a multiple of 1/16."""
    have = names(s, lambda t: t not in INTS)
    k = R.randrange(6) if depth > 0 else R.randrange(2)
    if k < 2 and have:
        return pick(have)
    a = (f"(({pick(['float', 'double'])})({pick(['signed char', 'unsigned char', 'short'])})"
         f"{integer(s, max(depth - 1, 0))})")
    if k < 3:
        return a
    if k == 3:
        return f"({a} * {pick(['0.5', '0.25', '0.5f', '2.0', '(-1.0)', '3.0f'])})"
    return f"({a} {pick(['+', '-'])} (double)(signed char){integer(s, depth - 1)})"


def whole(s, depth):
    """An integer from a floating point number that fits, perhaps one that was
    an integer and has been rounded."""
    k = R.randrange(5)
    a = integer(s, depth)
    f = pick(["float", "double"])
    if SHORT and k < 2:
        k = 3
    if k == 0:
        return f"((long long)({f})((long long){a} >> 1))"
    if k == 1:
        return f"((unsigned long long)({f})((unsigned long long){a} >> 1))"
    if k == 2:
        return f"((unsigned)(double)(unsigned){a})"
    if k == 3:
        return f"((int)({f})((int){a} >> {pick([1, 8])}))"
    return f"(({pick(['int', 'int' if SHORT else 'long long'])}){real(s, depth)})"


def value(s, t, depth=2):
    if t in INTS:
        return integer(s, depth)
    if R.random() < .5:
        return f"({t})(short)({integer(s, depth)} & 1023)"
    return f"({t})(signed char){integer(s, depth)} * {pick(['0.5', '0.25', '1.0'])}"


class Function:
    def __init__(self, index, earlier):
        self.earlier = earlier
        self.parameters = [pick(TYPES) for _ in range(R.randrange(1, 6))]
        self.name = f"f{index}"
        self.loops = self.jumps = 0
        self.volatile = []

    def call(self, s):
        f = pick(self.earlier)
        return f"{f.name}({', '.join(value(s, t, 1) for t in f.parameters)})"

    def statement(self, s, depth, indent, jump):
        p = "\t" * indent
        # between setjmp() and longjmp() only volatile variables change
        can = [n for n in s if n[0] != "i"] if jump is None else self.volatile
        k = R.randrange(13) if depth > 0 else R.randrange(5)
        if jump is not None and R.random() < .3:
            to = pick(["0", "1", "7", "-3", integer(s, 1) + " & 255"])
            return f"{p}if ({integer(s, 1)}) longjmp({self.name}_env{jump}, {to});\n"
        if k < 3 and can:
            n = pick(can)
            return f"{p}{n} = {value(s, s[n], 3)};\n"
        if k == 4 and self.earlier and self.loops == 0:
            return f"{p}MIX({self.call(s)});\n"
        if k == 4:
            return f"{p}MIX({real(s, 2)} * 16);\n"
        if k in (5, 6):
            text = f"{p}if ({integer(s, 2)}) {{\n{self.block(s, depth - 1, indent + 1, jump)}{p}}}"
            if R.random() < .5:
                text += f" else {{\n{self.block(s, depth - 1, indent + 1, jump)}{p}}}"
            return text + "\n"
        if k in (7, 8) and self.loops < 2 and jump is None:
            i, n = f"i{self.loops}", R.randrange(1, 6)
            self.loops += 1
            body = self.block(s, depth - 1, indent + 1, jump)
            self.loops -= 1
            head = pick([f"for ({i} = 0; {i} < {n}; {i}++)", f"for ({i} = {n}; {i} > 0; {i}--)",
                         f"for ({i} = {n}; {i}--; )"])
            return f"{p}{head} {{\n{body}{p}}}\n"
        if k == 9:
            cases = R.sample(range(-3, 9) if R.random() < .7 else range(0, 5000, 7), R.randrange(2, 6))
            text = (f"{p}switch ({pick(['(int)', '(int)', '(unsigned)' if SHORT else '(long long)'])}{integer(s, 1)} & "
                    f"{pick([7, 7, 4095])}) {{\n")
            for c in cases:
                text += f"{p}case {c}:\n{self.block(s, depth - 1, indent + 1, jump, 1)}"
                if R.random() < .7:
                    text += f"{p}\tbreak;\n"
            return text + f"{p}default:\n{self.block(s, 0, indent + 1, jump, 1)}{p}}}\n"
        if k == 10 and jump is None:
            return (f"{p}s.{pick('abcde')} = {integer(s, 2)}; t = s; MIX(t.a); MIX(t.b + t.c); "
                    "MIX(t.d); MIX(t.e);\n")
        if k > 10 and self.volatile and jump is None and self.loops == 0:
            n = self.jumps
            self.jumps += 1
            return (f"{p}if (setjmp({self.name}_env{n}) == 0) {{\n"
                    f"{self.block(s, depth - 1, indent + 1, n, 4)}{p}}} else\n{p}\tMIX({n} + 77);\n")
        return f"{p}MIX({integer(s, 3)});\n"

    def block(self, s, depth, indent, jump=None, count=0):
        return "".join(self.statement(s, depth, indent, jump)
                       for _ in range(count or R.randrange(1, 4)))

    def text(self):
        s = {f"p{n}": t for n, t in enumerate(self.parameters)}
        declared = ""
        for n in range(R.randrange(3, 8)):
            t, v = pick(TYPES), ""
            if R.random() < .4:
                v = "volatile "
                self.volatile.append(f"v{n}")
            declared += f"\t{v}{t} v{n} = {value(s, t, 1)};\n"
            s[f"v{n}"] = t
        s["i0"] = s["i1"] = "int"
        result = pick(list(INTS))
        body = self.block(s, 3, 1, None, R.randrange(4, 9))
        end = "".join(f"\tMIX({n if t in INTS else n + ' * 16'});\n" for n, t in s.items())
        envs = "".join(f"static jmp_buf {self.name}_env{n};\n" for n in range(self.jumps))
        parameters = ", ".join(f"{t} p{n}" for n, t in enumerate(self.parameters))
        return (f"{envs}{pick(['static ', ''])}{result} {self.name}({parameters})\n{{\n{declared}"
                "\tint i0 = 0, i1 = 0;\n\tstruct s s, t;\n"
                f"\ts.a = 1; s.b = 2; s.c = 3; s.d = 4; s.e = 5;\n{body}{end}"
                f"\treturn {value(s, result, 2)};\n}}\n\n")


text = """#include <stdio.h>
#include <setjmp.h>

struct s { signed char a; short b; unsigned char c; int d; long long e; };
static unsigned h = 1;
static void mix(long long x)
{
	h = (h ^ (unsigned)x) * 16777619u + (h >> 15);
	h = (h ^ (unsigned)(x >> 32)) * 16777619u + (h >> 13);
}
#define MIX(x) mix((long long)(x))
"""
if SHORT:
    text = text.replace("	h = (h ^ (unsigned)(x >> 32)) * 16777619u + (h >> 13);\n", "").replace("long long", "int")
print(text)
functions = []
for n in range(R.randrange(2, 5)):
    functions.append(Function(n, list(functions)))
    print(functions[-1].text(), end="")
print("int main(void)\n{")
for f in functions:
    for _ in range(3):
        print(f"\tMIX({f.name}({', '.join(value({}, t, 1) for t in f.parameters)}));")
        print('\tprintf("%08x\\n", h);')
print("\treturn 0;\n}")
