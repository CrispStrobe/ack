#!/usr/bin/env python3
"""Write a random C program that prints what it computed.

    generate.py SEED > program.c

The program is ANSI C and has the same result with a 16-bit and a 32-bit int
only by chance, so compare compilers with the same int size. It avoids
undefined behaviour except signed overflow and shifts of negative values:
compile the reference with -fwrapv -fno-strict-aliasing.
"""
import random
import sys

TYPES = ["int", "unsigned", "signed char", "unsigned char", "long", "unsigned long"]


class Scope:
    """What the statements of one function may use."""

    def __init__(self):
        self.vars = []      # (name, type, its address may not be taken)
        self.arrays = []    # (name, type, length: a power of two)
        self.pointers = []  # (name, type)
        self.structs = []
        self.struct_pointers = []
        self.loops = 0
        self.counters = []


class Generator:
    def __init__(self, seed):
        self.rnd = random.Random(seed)
        self.p = self.rnd.random
        self.int = self.rnd.randint
        self.pick = self.rnd.choice
        self.lines = []
        self.globals = []
        self.arrays = []
        self.functions = []  # (name, result, parameter types, kind)
        self.initialize = self.p() < .5

    def line(self, text):
        self.lines.append(text)

    # Expressions

    def constant(self):
        k = self.int(0, 9)
        if k < 5:
            return str(self.int(-20, 40))
        if k < 7:
            return str(self.pick([0, 1, 2, -1, 255, 256, 127, 128, -128, 63, 64, 65]))
        if k < 8:
            return f"0x{self.int(0, 65535):x}u"
        return f"{self.int(-100000, 100000)}L"

    def lvalue(self, s):
        k = self.p()
        if k < .5 and s.vars:
            return self.pick(s.vars)[0]
        if k < .62:
            return self.pick(self.globals)[0]
        if k < .74:
            a = self.pick(s.arrays + self.arrays)
            return f"{a[0]}[{self.index(s, a[2])}]"
        if k < .84 and s.pointers:
            q = self.pick(s.pointers)
            return self.pick([f"*{q[0]}", f"{q[0]}[0]"])
        if k < .95 and (s.structs or s.struct_pointers):
            base = self.pick([v + "." for v in s.structs] + [v + "->" for v in s.struct_pointers])
            return base + self.pick(["a", "b", "c", "e", f"d[{self.index(s, 4)}]", "a", "c"])
        return self.pick(s.vars)[0] if s.vars else self.pick(self.globals)[0]

    def index(self, s, length):
        if self.p() < .4:
            return str(self.int(0, length - 1))
        if s.counters and self.p() < .5:
            return f"{self.pick(s.counters)} & {length - 1}"
        return f"({self.expr(s, 1)}) & {length - 1}"

    def expr(self, s, depth):
        if depth <= 0 or self.p() < .2:
            return self.constant() if self.p() < .3 else self.lvalue(s)
        k = self.p()

        def sub():
            return self.expr(s, depth - 1)

        if k < .05:
            return f"({sub()} * {self.int(-130, 130)})"
        if k < .45:
            return f"({sub()} {self.pick(['+', '-', '*', '&', '|', '^', '+', '-'])} {sub()})"
        if k < .55:
            return f"({sub()} {self.pick(['<', '>', '<=', '>=', '==', '!='])} {sub()})"
        if k < .63:
            count = str(self.int(0, 15)) if self.p() < .6 else f"({sub()}) & 15"
            return f"({sub()} {self.pick(['<<', '>>'])} ({count}))"
        if k < .69:
            divisor = (str(self.pick([1, -1]) * self.int(2, 99)) if self.p() < .6
                       else f"(({sub()}) & 63) + 1")
            return f"({sub()} {self.pick(['/', '%'])} ({divisor}))"
        if k < .77:
            return f"({self.pick(['-', '~', '!'])}({sub()}))"
        if k < .87:
            return f"(({self.pick(TYPES)})({sub()}))"
        if k < .95:
            return f"({sub()} {self.pick(['&&', '||'])} {sub()})"
        return f"({sub()} ? {sub()} : {sub()})"

    def call(self, s, f):
        name, _, parameters, kind = f
        if kind == "callback":
            return f"{name}({self.pick(['h0', 'h1', 'h2'])}, {self.expr(s, 1)}, {self.expr(s, 1)})"
        if kind == "varargs":
            n = self.int(0, 4)
            return f"{name}({n}" + "".join(f", (int)({self.expr(s, 1)})" for _ in range(n)) + ")"
        args = []
        for t in parameters:
            if t == "int *":
                args.append(self.pick(["&" + v[0] for v in s.vars if v[1] == "int" and not v[2]]
                                      + ["&gs.a"]))
            elif t == "struct S":
                args.append(self.pick(s.structs + ["gs", f"gt[{self.int(0, 3)}]"]))
            elif t == "struct S *":
                args.append(self.pick(["&" + v for v in s.structs]
                                      + ["&gs", f"&gt[{self.int(0, 3)}]"] + s.struct_pointers))
            elif t == "end":  # the end of an array of at least four ints
                args.append(self.pick([f"{a[0]} + {a[2]}" for a in s.arrays + self.arrays
                                       if a[1] == "int"] or ["ge + 4"]))
            else:
                args.append(self.expr(s, 2))
        return f"{name}({', '.join(args)})"

    # Statements

    def block(self, s, me, count, indent):
        for _ in range(count):
            self.statement(s, me, indent)

    def statement(self, s, me, indent):
        pad = "  " * indent
        k = self.p()
        if k < .34:
            op = self.pick(["=", "=", "=", "+=", "-=", "^=", "|=", "&=", "*="])
            self.line(f"{pad}{self.lvalue(s)} {op} {self.expr(s, self.int(1, 3))};")
        elif k < .40:
            self.line(f"{pad}({self.lvalue(s)}){self.pick(['++', '--'])};")
        elif k < .52:
            others = [f for f in self.functions if f[0] != me]
            if not others:
                return
            f = self.pick(others)
            call = self.call(s, f)
            if f[1] == "struct S":
                self.line(f"{pad}{self.pick(s.structs + ['gs', 'gt[2]'])} = {call};")
            elif self.p() < .8:
                self.line(f"{pad}{{ {f[1]} u = {call}; {self.lvalue(s)} = u; }}")
            else:
                self.line(f"{pad}{call};")
        elif k < .62 and indent < 4:
            self.line(f"{pad}if ({self.expr(s, 2)}) {{")
            self.block(s, me, self.int(1, 3), indent + 1)
            if self.p() < .5:
                self.line(pad + "} else {")
                self.block(s, me, self.int(1, 3), indent + 1)
            self.line(pad + "}")
        elif k < .72 and s.loops < 2:
            self.loop(s, me, indent)
        elif k < .78 and indent < 4:
            self.switch(s, me, indent)
        elif k < .84 and s.structs:
            source = "*" + s.struct_pointers[0] if s.struct_pointers else "gt[3]"
            self.line(f"{pad}{self.pick(s.structs)} = "
                      f"{self.pick(s.structs + ['gs', 'gt[1]', source])};")
        elif k < .88 and s.pointers:
            q = self.pick(s.pointers)
            targets = self.addresses(s, q[1], lambda n: f"({self.index(s, n)})")
            if targets:
                self.line(f"{pad}{q[0]} = {self.pick(targets)};")
        elif k < .91 and s.struct_pointers:
            targets = ["&gs", f"gt + (({self.expr(s, 1)}) & 3)"] + ["&" + v for v in s.structs]
            self.line(f"{pad}{self.pick(s.struct_pointers)} = {self.pick(targets)};")
        elif k < .94:
            self.line(f"{pad}{self.pick(['wo', 'wol'])} = {self.expr(s, 1)};")
        elif k < .97:
            a = self.pick(s.arrays + self.arrays)
            self.walk(s, a, pad)
        else:
            self.line(f"{pad}hex((long)({self.expr(s, 2)}));")

    def walk(self, s, a, pad):
        """Step a pointer through an array."""
        type_, name, n = a[1], a[0], a[2]
        step = self.int(1, 3)
        times = (n - 1) // step
        down = f"{type_} *q = {name} + {n - 1}; long u = 0; int j"
        up = f"{type_} *q = {name}; long u = 0; int j"
        text = self.pick([
            f"{type_} *q = {name} + {n}; long u = 0; while (q > {name}) u = u * 3 + *--q",
            f"{down}; for (j = 1; j < {n}; j++) u = u * 3 + *q--",
            f"{up}; for (j = 1; j < {n}; j++) u = u * 3 + *q++",
            f"{down}; for (j = 0; j < {times}; j++) {{ u = u * 3 + *q; q -= {step}; }}",
            f"{up}; for (j = 0; j < {times}; j++) {{ u = u * 3 + *q; q += {step}; }}",
            f"{down}; for (j = 1; j < {n}; j++) {{ u += *q; *q-- = u; }}",
            f"{up}; {type_} **r = &q; for (j = 1; j < {n}; j++) u = u * 3 + *(*r)++; "
            f"while (--j) u += *(*r)--"])
        self.line(f"{pad}{{ {text}; {self.lvalue(s)} ^= u; }}")

    def addresses(self, s, type_, index):
        return ([f"&{v[0]}" for v in s.vars if v[1] == type_ and not v[2]]
                + [f"{a[0]} + {index(a[2])}" for a in s.arrays + self.arrays if a[1] == type_])

    def loop(self, s, me, indent):
        pad = "  " * indent
        i = f"i{s.loops}"
        n = self.int(1, 6)
        self.line(pad + self.pick([f"for ({i} = 0; {i} < {n}; {i}++) {{",
                                   f"for ({i} = {n}; {i} > 0; {i}--) {{",
                                   f"{i} = {n}; while ({i}--) {{"]))
        s.loops += 1
        s.counters.append(i)
        self.block(s, me, self.int(1, 3), indent + 1)
        if self.p() < .2:
            self.line(f"{pad}  if ({self.expr(s, 1)}) {self.pick(['break', 'continue'])};")
        self.line(pad + "}")
        s.loops -= 1
        s.counters.pop()

    def switch(self, s, me, indent):
        pad = "  " * indent
        type_ = self.pick(["int", "int", "long"])
        scale = self.pick([1, 1, 1000, 100000] if type_ == "long" else [1, 1, 1000])
        self.line(f"{pad}switch ((({type_})({self.expr(s, 1)}) & {self.pick([3, 7, 15])})"
                  f" * {scale}{'L' if type_ == 'long' else ''}) {{")
        for value in self.rnd.sample(range(8), self.int(1, 5)):
            self.line(f"{pad}case {value * scale}{'L' if type_ == 'long' else ''}: ;")
            self.block(s, me, 1, indent + 1)
            if self.p() < .7:
                self.line(pad + "  break;")
        if self.p() < .6:
            self.line(pad + "default: ;")
            self.block(s, me, 1, indent + 1)
        self.line(pad + "}")

    # Functions

    def storage(self):
        return self.pick(["static ", ""])

    def function(self, number):
        name = f"f{number}"
        k = self.p()
        if k < .08 and number:
            result = self.pick(["t + f(b, a)", "f(t, a)", "t"])
            self.line(f"{self.storage()}int {name}(fnp f, int a, int b) "
                      f"{{ int t = f(a, b); return {result}; }}")
            self.functions.append((name, "int", [], "callback"))
        elif k < .16:
            self.line(f"int {name}(int n, ...) {{ va_list ap; int t = 1; va_start(ap, n); "
                      "while (n-- > 0) t = t * 7 + va_arg(ap, int); va_end(ap); return t; }")
            self.functions.append((name, "int", [], "varargs"))
        elif k < .24:
            self.line(f"{self.storage()}int {name}(int *e, int k) {{ int t = k; int j; "
                      f"for (j = 1; j <= {self.int(1, 4)}; j++) t = t * 5 + e[-j]; "
                      f"{self.pick(['e[-1] += k;', ''])} return t; }}")
            self.functions.append((name, "int", ["end", "int"], "plain"))
        elif k < .30:
            self.line(f"long {name}(int n, long a, int b) {{ if ((n &= 7) == 0) return a + b; "
                      f"return {name}(n - 1, a {self.pick(['+', '^', '-'])} b, "
                      f"b + {self.int(1, 9)}) + n; }}")
            self.functions.append((name, "long", ["int", "long", "int"], "plain"))
        else:
            self.plain_function(name)

    def plain_function(self, name):
        s = Scope()
        result = self.pick(TYPES + ["struct S"] if self.p() < .5 else TYPES)
        types, declarations = [], []
        for j in range(self.int(0, 4)):
            t = self.pick(TYPES + ["int *", "struct S", "struct S *"])
            types.append(t)
            declarations.append(f"{t} p{j}")
            if t == "int *":
                s.pointers.append((f"p{j}", "int"))
            elif t == "struct S":
                s.structs.append(f"p{j}")
            elif t == "struct S *":
                s.struct_pointers.append(f"p{j}")
            else:
                s.vars.append((f"p{j}", t, False))
        self.line(f"{self.storage()}{result} {name}({', '.join(declarations) or 'void'}) {{")
        self.line("  int i0 = 0, i1 = 0;")
        zero = " = { 0 }" if self.initialize else ""
        start = []
        for j in range(self.int(1, 6)):
            t = self.pick(TYPES)
            kind = self.pick(["", "", "", "register ", "volatile ", "static "]) if self.p() < .5 else ""
            value = ""
            if kind == "static " or self.initialize or self.p() < .5:
                value = f" = {self.int(-9, 99)}"
            self.line(f"  {kind}{t} v{j}{value};")
            start.append(f"  v{j} = {self.int(-99, 99)};")
            s.vars.append((f"v{j}", t, kind not in ("", "static ")))
        for j in range(self.int(0, 2)):
            t, n = self.pick(TYPES), self.pick([4, 8])
            self.line(f"  {t} a{j}[{n}]{zero};")
            start.append(f"  for (i0 = 0; i0 < {n}; i0++) a{j}[i0] = i0 * {self.int(1, 50)};")
            s.arrays.append((f"a{j}", t, n))
        for j in range(self.int(0, 2)):
            self.line(f"  struct S s{j}{zero};")
            start.append(f"  s{j} = {self.pick(['gs', 'gt[1]'])};")
            s.structs.append(f"s{j}")
        for j in range(self.int(0, 2)):
            t = self.pick(TYPES)
            targets = self.addresses(s, t, lambda n: str(self.int(0, n - 1)))
            if targets:
                self.line(f"  {t} *q{j}{' = 0' if self.initialize else ''};")
                start.append(f"  q{j} = {self.pick(targets)};")
                s.pointers.append((f"q{j}", t))
        if self.p() < .3:
            self.line(f"  struct S *sp{' = &gs' if self.initialize else ''};")
            start.append(f"  sp = {self.pick(['&gs', 'gt + 2'] + ['&' + v for v in s.structs])};")
            s.struct_pointers.append("sp")
        self.lines.extend(start)
        self.block(s, name, self.int(2, 9), 1)
        if result == "struct S":
            self.line(f"  return {self.pick(s.structs + ['gs', 'gt[3]'])};")
        else:
            self.line(f"  return {self.expr(s, 2)};")
        self.line("}")
        self.functions.append((name, result, types, "plain"))

    def program(self):
        self.line('#include "output.h"')
        self.line("#include <stdarg.h>")
        self.line("struct S { int a; unsigned char b; long c; signed char d[4]; "
                  "struct S *n; unsigned e; };")
        self.line("typedef int (*fnp)(int, int);")
        for i in range(self.int(2, 6)):
            t = self.pick(TYPES)
            volatile = "volatile " if self.p() < .12 else ""
            self.line(f"{self.storage()}{volatile}{t} g{i} = {self.int(-120, 120)};")
            self.globals.append((f"g{i}", t))
        for i in range(self.int(1, 3)):
            t, n = self.pick(TYPES), self.pick([4, 8, 16])
            values = ", ".join(str(self.int(-99, 99)) for _ in range(n))
            self.line(f"{self.storage()}{t} ga{i}[{n}] = {{ {values} }};")
            self.arrays.append((f"ga{i}", t, n))
        self.line("struct S gs, gt[4]; int ge[4] = { 5, -6, 7, 800 };")
        self.line("static int wo; static long wol;")
        self.line("int h0(int a, int b) { return a - b * 2; }")
        self.line("int h1(int a, int b) { return a * b + g0; }")
        self.line("int h2(int a, int b) { gs.a += a; return b ^ a; }")
        self.copies = [self.copy(i) for i in range(2)]
        for i in range(self.int(3, 8)):
            self.function(i)
        self.main()
        return "\n".join(self.lines) + "\n"

    def copy(self, i):
        """Set a member of a small struct, copy over it and read it back."""
        types = [self.pick(TYPES) for _ in range(self.int(1, 4))]
        n = len(types)
        members = " ".join(f"{t} m{j};" for j, t in enumerate(types))
        self.line(f"struct C{i} {{ {members} }};")
        self.line(f"static long c{i}(int x, struct C{i} *q) {{ struct C{i} t; "
                  f"t.m{self.int(0, n - 1)} = x; t = *q; "
                  f"{self.pick(['', f'q->m{self.int(0, n - 1)} += x; ', '*q = t; '])}"
                  f"return {' * 3 + '.join(f'(long)t.m{j}' for j in range(n))}; }}")
        return i, n

    def main(self):
        self.line("int main(void) {")
        self.line("  int k, z; int v0 = 3; struct S s0;")
        self.line("  gs.a = 11; gs.b = 22; gs.c = 333333L; gs.e = 40000u; gs.n = 0;")
        self.line("  gs.d[0] = -4; gs.d[1] = 5; gs.d[2] = -6; gs.d[3] = 7;")
        self.line("  for (k = 0; k < 4; k++) { gt[k] = gs; gt[k].a = k * 77; gt[k].c -= k; }")
        self.line("  s0 = gs;")
        for i, n in self.copies:
            values = ", ".join(str(self.int(-120, 120)) for _ in range(n))
            self.line(f"  {{ struct C{i} c = {{ {values} }}; "
                      f"hex(c{i}({self.int(1, 99)}, &c)); hex(c.m{n - 1}); }}")
        self.line("  for (k = 0; k < 2; k++) {")
        s = Scope()
        s.vars = [("v0", "int", False)]
        s.structs = ["s0"]
        for f in self.functions:
            if f[1] == "struct S":
                self.line(f"    s0 = {self.call(s, f)}; hex(s0.c + s0.a + s0.d[2]);")
            else:
                self.line(f"    hex((long)({self.call(s, f)}));")
        for name, _ in self.globals:
            self.line(f"    hex((long){name});")
        for name, _, length in self.arrays:
            self.line(f"    for (z = 0; z < {length}; z++) hex((long){name}[z]);")
        self.line("    for (z = 0; z < 4; z++) {")
        self.line("      hex(gt[z].a); hex(gt[z].b); hex(gt[z].c); hex(gt[z].d[z]); hex(gt[z].e);")
        self.line("    }")
        self.line("    hex(gs.a); hex(gs.b); hex(gs.c); hex(gs.d[1]); hex(gs.e); hex(v0); hex(s0.c);")
        self.line("  }")
        self.line("  end();")
        self.line("  return 0;")
        self.line("}")


if __name__ == "__main__":
    sys.stdout.write(Generator(int(sys.argv[1])).program())
