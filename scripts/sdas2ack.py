#!/usr/bin/env python3
"""Convert sdas8051 assembly to the i51 assembler of ACK (I51-PLAN M5.1).

    sdas2ack.py in.asm > out.s

The subset (doc: mach/i51/README, section 6):

  instructions   as sdas8051 writes them (the mnemonics and operand forms
                 are the same; scripts/test-i51-as.py checks all 255); AJMP/ACALL
                 only to a label in the same .org area (or an absolute
                 address): the linker rebuilds the 11-bit target within
                 one section
  comments       ; ...
  labels         name:   name:: (global)   n$: (local, scoped between
                 ordinary labels, as in sdas)
  numbers        0x1F  0h1F  0b101  0o17  0q17  0d31  31  017 (decimal,
                 as in sdas8051)  'c
  bits           NAME.n where NAME is a bit-addressable SFR address
                 (PSW.3 after PSW = 0xd0), as sdas8051; a bit address
                 also works as a plain number (clr 0x21)
  .area NAME     ignored (one code area; only (ABS) or a plain area)
  .org N         starts an area at N (at most three: each becomes a section
                 the linker places there; the first line of the output
                 gives em_led's -b flags)
  ( )            in expressions; written as ACK's [ ]
  .globl a, b    .define a, b
  .equ a, v      a = v       (also "a = v" and "a == v")
  .db .byte .fcb .dw .word .fdb   data; .dw is big-endian, as in sdas8051
  .ascii "s"  .asciz "s"  .ds/.blkb n

Anything else stops the conversion with the line number: a construct that
is silently dropped is worse than one that is refused.
"""
import re
import sys

# The sections .org areas go in, in order (aslod reads the four of an
# ACK image; .bss holds no bytes).
AREAS = [".text", ".rom", ".data"]

# sdas8051's numbers: a radix prefix (0x/0h hex, 0o/0q octal, 0b binary,
# 0d decimal) or decimal -- a leading zero does not mean octal, and a
# suffix such as 33h is not accepted (checked against sdas8051).
NUM = re.compile(r"(?<![\w.$])(0[xXhH][0-9A-Fa-f]+|0[oOqQ][0-7]+|0[bB][01]+|"
                 r"0[dD][0-9]+|[0-9]+)(?![\w$])")


def number(tok):
    t = tok.lower()
    if t[:2] in ("0x", "0h"):
        return int(t[2:], 16)
    if t[:2] in ("0o", "0q"):
        return int(t[2:], 8)
    if t[:2] == "0b":
        return int(t[2:], 2)
    if t[:2] == "0d":
        return int(t[2:])
    if not t.isdigit():
        raise ValueError(tok)
    return int(t, 10)


class Error(Exception):
    pass


class Converter:
    def __init__(self):
        self.scope = 0
        self.out = [".sect .text"]
        self.bases = [0]     # base of each code section: .text, then one per .org
        self.used = False    # the current section has contents
        self.bits = {}  # symbol -> value, for name.bit

    def local(self, name):
        return f".Lsdas{self.scope}_{name}"

    def expr(self, text):
        """sdas expression -> ACK expression."""
        def char(m):
            return str(ord(m.group(1)))
        text = re.sub(r"'(.)'?", char, text)
        text = re.sub(r"\b(\d+)\$", lambda m: self.local(m.group(1)), text)

        def bit(m):
            base, b = m.group(1), int(m.group(2))
            if base.lower() in ("a", "acc"):
                return f"0x{0xe0 + b:02x}"
            try:
                v = number(base)
            except ValueError:
                if base in self.bits:
                    v = self.bits[base]
                else:
                    return f"[{base}+{b}]"  # a bit-addressable SFR symbol
            if 0x20 <= v <= 0x2f:
                return f"0x{(v - 0x20) * 8 + b:02x}"
            if v >= 0x80 and v % 8 == 0:
                return f"0x{v + b:02x}"
            raise Error(f"{m.group(0)} is not bit-addressable")
        text = re.sub(r"\b([0-9A-Za-z_][\w]*)\.([0-7])\b", bit, text)
        text = NUM.sub(lambda m: str(number(m.group(1))), text)
        text = text.replace("(", "[").replace(")", "]")  # ACK groups with []
        text = text.replace("<", "").replace(">", "") if re.search(r"#[<>]", text) else text
        return text

    def label(self, name, glob):
        if re.fullmatch(r"\d+\$", name):
            self.out.append(f"{self.local(name[:-1])}:")
            return
        self.scope += 1  # an ordinary label starts a new local scope
        if glob:
            self.out.append(f".define {name}")
        self.out.append(f"{name}:")

    def data(self, directive, args):
        self.used = True
        items = split_args(args)
        if directive in (".db", ".byte", ".fcb"):
            out = []
            for it in items:
                if it.startswith('"'):
                    out += [str(ord(c)) for c in unquote(it)]
                else:
                    out.append(self.expr(it))
            self.out.append("\t.data1 " + ", ".join(out))
        else:  # .dw: big-endian, as the i51 assembler's own .dw
            for it in items:
                self.out.append(f"\t.dw {self.expr(it)}")

    def line(self, raw):
        text = strip_comment(raw).strip()
        if not text:
            return
        m = re.match(r"^(\d+\$|[A-Za-z_.][\w.]*)(::?)\s*(.*)$", text)
        if m and not re.match(r"^\.?[A-Za-z_]\w*\s*(==?)", text):
            self.label(m.group(1), m.group(2) == "::")
            text = m.group(3).strip()
            if not text:
                return
        m = re.match(r"^([A-Za-z_]\w*)\s*==?\s*(.+)$", text)
        if m:
            self.equ(m.group(1), m.group(2))
            return
        word, _, args = text.partition(" ")
        args = args.strip()
        if "\t" in word:
            word, _, more = word.partition("\t")
            args = (more + " " + args).strip()
        d = word.lower()
        if d == ".area":
            if not re.fullmatch(r"\w+(\s*\((ABS|REL|CON|OVR)(\s*,\s*(ABS|REL|CON|OVR))*\))?",
                                args, re.I):
                raise Error(f"unsupported .area {args}")
        elif d == ".org":
            # A new section at that address, placed by the linker (-b):
            # padding computed from "." would move when the assembler
            # resizes branches.
            base = number(self.expr(args)) if re.fullmatch(r"\d+", self.expr(args)) else None
            if base is None:
                raise Error(f".org needs a constant: {args}")
            if not self.used and len(self.bases) == 1:
                self.bases[0] = base
            elif len(self.bases) == len(AREAS):
                raise Error(f"at most {len(AREAS)} .org areas")
            else:
                self.bases.append(base)
                self.out.append(f".sect {AREAS[len(self.bases) - 1]}")
            self.used = False
        elif d == ".globl":
            self.out.append(".define " + ", ".join(a.strip() for a in args.split(",")))
        elif d == ".equ":
            name, _, value = args.partition(",")
            self.equ(name.strip(), value.strip())
        elif d in (".db", ".byte", ".fcb", ".dw", ".word", ".fdb"):
            self.data(d, args)
        elif d in (".ascii", ".asciz", ".str", ".strz"):
            self.used = True
            s = unquote(args.strip())
            if d in (".asciz", ".strz"):
                s += "\0"
            self.out.append("\t.data1 " + ", ".join(str(ord(c)) for c in s))
        elif d in (".ds", ".blkb", ".rmb"):
            self.used = True
            self.out.append(f"\t.space {self.expr(args)}")
        elif d.startswith("."):
            raise Error(f"unsupported directive {word}")
        else:
            self.out.append(f"\t{word.lower()} {self.expr(args)}".rstrip())
            self.used = True

    def equ(self, name, value):
        try:
            self.bits[name] = number(value.strip())
        except ValueError:
            pass
        self.out.append(f"{name} = {self.expr(value)}")


def strip_comment(line):
    out, quote = [], None
    for c in line:
        if quote:
            out.append(c)
            if c == quote:
                quote = None
        elif c in "\"'":
            quote = c
            out.append(c)
        elif c == ";":
            break
        else:
            out.append(c)
    return "".join(out)


def split_args(args):
    items, cur, quote = [], "", None
    for c in args:
        if quote:
            cur += c
            if c == quote:
                quote = None
        elif c == '"':
            quote = c
            cur += c
        elif c == ",":
            items.append(cur.strip())
            cur = ""
        else:
            cur += c
    if cur.strip():
        items.append(cur.strip())
    return items


def unquote(s):
    s = s.strip()
    if len(s) < 2 or s[0] != s[-1] or s[0] not in "\"'/":
        raise Error(f"expected a string: {s}")
    return s[1:-1].encode().decode("unicode_escape")


def convert(text):
    """-> (ACK source, em_led base flags)"""
    c = Converter()
    for n, raw in enumerate(text.splitlines(), 1):
        try:
            c.line(raw)
        except Error as e:
            raise Error(f"line {n}: {e}")
    # One .org area per section, .text first; their bases go to em_led.
    head = [".sect .text", ".sect .rom", ".sect .data", ".sect .bss"]
    flags = [f"-b{i}:0x{b:04x}" for i, b in enumerate(c.bases)]
    return "\n".join(head + c.out) + "\n", flags


def main():
    src = open(sys.argv[1]).read() if len(sys.argv) > 1 else sys.stdin.read()
    try:
        text, flags = convert(src)
        sys.stdout.write(f"! em_led flags: {' '.join(flags)}\n" + text)
    except Error as e:
        sys.exit(f"sdas2ack: {e}")


if __name__ == "__main__":
    main()
