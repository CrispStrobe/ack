#!/usr/bin/env python3
"""Assemble Intel ASM51 / Keil A51 style 8051 assembly with ACK (I51-PLAN M5.1).

    asm51toack.py --staging <ack prefix> in.a51 -o out.ihx [--plat stc12] [--keep DIR]

The dialect most 8051 teaching code is written in: ORG/END, 0FFH numbers,
predefined SFR names. The source is converted to the i51 assembler of ACK,
assembled with it and linked with em_led; the output is Intel HEX.

Accepted (anything else stops with the line number):

  comments      ; ...
  labels        NAME:   (symbols are case-insensitive, as in ASM51)
  numbers       0FFH  1010B  17Q / 17O  25D  25  'c'  ($ = location counter)
  operators     + - * / MOD SHL SHR AND OR XOR NOT HIGH LOW ( )
  bits          NAME.n / 20H.n for bit-addressable bytes; SBIT NAME = P1^0
  directives    ORG  END  DB ('...' or "..." strings)  DW (big-endian)  DS
                NAME EQU|SET|DATA|IDATA|XDATA|BIT|CODE value
                (NAME EQU R7 names a register)
                USING n (no effect)
  modules       relocatable modules as Keil's A51 writes them: NAME, PUBLIC,
                EXTRN, SEGMENT CODE|DATA|IDATA|BIT|XDATA, RSEG, CSEG/DSEG/
                ISEG/BSEG/XSEG AT, DS/DBIT in data segments (placed as a
                linker would: DATA from 08H, IDATA after it, BIT from 0,
                XDATA from 0), '?' in names. A module with EXTRN is
                assembled to an object (exit status 3): it becomes an image
                only linked with the code defining those names.
  macros        NAME MACRO params / LOCAL / EXITM / ENDM, REPT n, IRP p,<list>,
                IRPC p,chars; & joins a parameter to text
  conditionals  IF/IFDEF/IFNDEF/ELSEIF/ELSE/ENDIF (and #if ... #endif) on constants
                (<> = < > <= >= and EQ NE LT LE GT GE)
  controls      $INCLUDE(...) of an MCU/SFR file, $MOD51/$MOD52/$NOMOD51,
                and listing controls: the 8052 SFR and bit names are always
                predefined (from mach/i51/parts/mcs51.json), except where
                the source defines a name itself
  branches      SJMP, Jcc, JB/JNB/JBC, DJNZ, CJNE always in their short
                form, as ASM51 assembles them (never widened to LJMP)
  JMP/CALL      generic, as ASEM-51 assembles them: to a label defined
                later LJMP/LCALL; to an earlier one SJMP if in range, else
                AJMP/ACALL in the same 2 KB page, else LJMP/LCALL
  vectors       RESET EXTI0 TIMER0 EXTI1 TIMER1 SINT TIMER2 (addresses
                from the part data's vector table)

Each ORG starts a new area; areas are laid out in address order. All areas
are one section, padded with zeros
up to the next ORG; the padding is found by assembling, measuring where
each area landed and repeating until every area starts at its ORG.
"""
import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BRANCHES = {"sjmp", "jz", "jnz", "jc", "jnc", "jb", "jnb", "jbc", "cjne", "djnz",
            "ajmp", "acall"}
REGS = {"a", "c", "ab", "dptr", "pc"} | {f"r{i}" for i in range(8)}
OPS = {"MOD": "%", "SHL": "<<", "SHR": ">>", "AND": "&", "OR": "|", "XOR": "^", "NOT": "~"}
NUM = re.compile(r"(?<![\w.])(0[xX][0-9A-Fa-f]+|[0-9][0-9A-Fa-f]*[Hh]|[01]+[Bb]|[0-7]+[QqOo]|[0-9]+[Dd]?)(?![\w])")
SEGDEF = re.compile(r"^([A-Za-z_?][\w?]*)\s+SEGMENT\s+(CODE|DATA|IDATA|BIT|XDATA)\b", re.I)
SYMDEF = re.compile(r"^([A-Za-z_?][\w?]*)\s+(EQU|SET|DATA|IDATA|XDATA|BIT|CODE)\s+(.+)$", re.I)


class Error(Exception):
    pass


class Unlinked(Exception):
    """Assembled to an object with unresolved external references."""
    def __init__(self, obj, names):
        super().__init__(obj)
        self.obj, self.names = obj, names


def sym(name):
    """An ASM51 symbol as an i51 assembler name: upper case, '?' allowed."""
    return name.upper().replace("?", "_Q")


def number(tok):
    t = tok.upper()
    if t.startswith("0X"):
        return int(t[2:], 16)
    if t.endswith("H"):
        return int(t[:-1], 16)
    if t.endswith("B"):
        return int(t[:-1], 2)
    if t[-1] in "QO":
        return int(t[:-1], 8)
    if t.endswith("D"):
        return int(t[:-1])
    return int(t)


def predefined():
    """The 8052 SFR and bit names, from the clean-room part data."""
    data = json.loads((ROOT / "mach/i51/parts/mcs51.json").read_text())
    sfr = {s["name"]: s["address"] for s in data["sfrs"]}
    names = dict(sfr)
    for b in data["bits"]:
        if re.fullmatch(r"[A-Z_]\w*", b["name"]):
            names.setdefault(b["name"], sfr[b["sfr"]] + b["bit"])
    # interrupt vector addresses, by the names ASM51 programs use for them
    vectors = sorted(v["address"] for v in data["vectors"])
    for name, addr in zip(["EXTI0", "TIMER0", "EXTI1", "TIMER1", "SINT", "TIMER2"], vectors):
        names.setdefault(name, addr)
    names.setdefault("RESET", 0)
    # pin functions as bit names: P3.7 RD, P1.0 T2 (the 8052's), ...
    for p in data.get("pins", []):
        port, bit = p["pin"][1:].split(".")
        for f in p["functions"]:
            if re.fullmatch(r"[A-Z_]\w*", f):
                names.setdefault(f, sfr[f"P{port}"] + int(bit))
    return names


def relative(op, ops):
    """A relative branch as fixed bytes: ASM51 never widens one (out of
    range is an error there), while the i51 assembler would turn it into
    an LJMP sequence. The displacement is a difference of two labels of
    one section, so it is known exactly."""
    def rel(n):
        # The displacement is the instruction's last byte, and "." in a
        # data list is the address of the item itself: the next
        # instruction starts at . + 1, whatever the length n.
        # "$" (ASM51's location counter, written ".") means the start of
        # the instruction: n - 1 bytes before the displacement byte.
        target = re.sub(r"(?<![\w.])\.(?![\w.])", f"[. - {n - 1}]", ops[-1])
        return f"[{target}] - [. + 1]"
    if op == "sjmp" and len(ops) == 1:
        return f"\t.data1 0x80, {rel(2)}"
    code = {"jc": 0x40, "jnc": 0x50, "jz": 0x60, "jnz": 0x70}.get(op)
    if code and len(ops) == 1:
        return f"\t.data1 {code}, {rel(2)}"
    code = {"jbc": 0x10, "jb": 0x20, "jnb": 0x30}.get(op)
    if code and len(ops) == 2:
        return f"\t.data1 {code}, {ops[0]}, {rel(3)}"
    if op == "djnz" and len(ops) == 2:
        m = re.fullmatch(r"r([0-7])", ops[0])
        if m:
            return f"\t.data1 {0xD8 + int(m.group(1))}, {rel(2)}"
        return f"\t.data1 0xD5, {ops[0]}, {rel(3)}"
    if op == "cjne" and len(ops) == 3:
        a, b = ops[0].replace(" ", ""), ops[1].strip()
        if a == "a" and b.startswith("#"):
            return f"\t.data1 0xB4, {b[1:]}, {rel(3)}"
        if a == "a":
            return f"\t.data1 0xB5, {b}, {rel(3)}"
        m = re.fullmatch(r"@r([01])", a)
        if m and b.startswith("#"):
            return f"\t.data1 {0xB6 + int(m.group(1))}, {b[1:]}, {rel(3)}"
        m = re.fullmatch(r"r([0-7])", a)
        if m and b.startswith("#"):
            return f"\t.data1 {0xB8 + int(m.group(1))}, {b[1:]}, {rel(3)}"
    return None


def strip_comment(line, literal_brackets=False):
    out, q, depth = [], None, 0
    for c in line:
        if c in "'\"" and (q is None or q == c):
            q = None if q else c
        if q is None and literal_brackets:
            if c == "<":
                depth += 1
            elif c == ">":
                depth = max(0, depth - 1)
        if c == ";" and q is None and depth == 0:
            break
        out.append(c)
    return "".join(out)


def split_args(s):
    items, cur, q = [], "", None
    for c in s:
        if c in "'\"" and (q is None or q == c):
            q = None if q else c
        if c == "," and q is None:
            items.append(cur.strip())
            cur = ""
        else:
            cur += c
    if cur.strip():
        items.append(cur.strip())
    return items


def macro_args(text):
    """Split macro arguments, preserving quoted text and nested <literals>.

    Only the outer literal brackets are removed at this expansion level.
    Empty arguments, including a trailing one, retain their positions.
    """
    if not text.strip():
        return []
    items, cur, quote, depth = [], [], None, 0
    for ch in text:
        if ch in "'\"" and (quote is None or quote == ch):
            quote = None if quote else ch
        elif quote is None:
            if ch == "<":
                depth += 1
            elif ch == ">":
                if depth == 0:
                    raise Error("unmatched literal bracket in macro argument")
                depth -= 1
            elif ch == "," and depth == 0:
                items.append("".join(cur).strip())
                cur = []
                continue
        cur.append(ch)
    if quote is not None:
        raise Error("unterminated quoted macro argument")
    if depth:
        raise Error("unterminated literal bracket in macro argument")
    items.append("".join(cur).strip())

    def unquote_literal(arg):
        out, quote, depth = [], None, 0
        for ch in arg:
            if ch in "'\"" and (quote is None or quote == ch):
                quote = None if quote else ch
            elif quote is None:
                if ch == "<":
                    depth += 1
                    if depth == 1:
                        continue
                elif ch == ">":
                    depth -= 1
                    if depth == 0:
                        continue
            out.append(ch)
        return "".join(out)

    return [unquote_literal(arg) for arg in items]


def substitute_macro(text, substitutions):
    """Bare parameter symbols expand; inside strings they require leading &.

    ASEM-51 removes one ampersand from each run per expansion, allowing a
    nested macro to retain its own substitution marker as &&.
    """
    word = re.compile(r"[A-Za-z_?][\w?]*")
    out, quote, marked, i = [], None, False, 0
    while i < len(text):
        ch = text[i]
        if ch == "&":
            end = i + 1
            while end < len(text) and text[end] == "&":
                end += 1
            out.append(text[i + 1:end])
            marked = True
            i = end
            continue
        match = word.match(text, i)
        if match and (i == 0 or not (text[i - 1].isalnum() or text[i - 1] in "_?")):
            token = match.group(0)
            out.append(substitutions.get(token.upper(), token) if quote is None or marked else token)
            i = match.end()
        else:
            if ch in "'\"" and (quote is None or quote == ch):
                quote = None if quote else ch
            out.append(ch)
            i += 1
        marked = False
    return "".join(out)


class Converter:
    def __init__(self):
        self.areas = []           # [(org, [lines])]
        self.defined = set()      # symbols the source defines (upper case)
        self.used = set()
        self.values = {}          # constant symbol values, for NAME.n
        self.pre = predefined()
        self.ended = False
        self.generic = []         # backward generic JMP/CALL: (kind, label, expr)
        self.aliases = {}         # NAME EQU R7 and the like
        # relocatable modules (Keil A51): segments, externals, conditionals
        self.segs = {}            # segment name -> type (CODE, DATA, ...)
        self.segsize = {}         # data segment -> bytes (bits for BIT)
        self.dlabels = []         # (symbol, segment or None, offset or address)
        self.dmode = None         # None (code), ("seg", name), ("abs", space, addr)
        self.externs = set()
        self.publics = []
        self.cond = []            # [(active, taken)] for IF/ELSE/ENDIF
        self.counters = {}        # DSEG/ISEG/BSEG/XSEG -> location counter
        self.macros = {}          # NAME -> (params, body lines)
        self.rec = None           # a definition being recorded: [kind, head, lines, depth]
        self.nlocal = 0           # LOCAL names are made unique as ??0001 ...
        self.depth = 0            # expansion nesting

    def area(self):
        if not self.areas:
            self.areas.append((0, []))
        return self.areas[-1][1]

    def expr(self, text):
        """ASM51 expression -> ACK expression."""
        out, i = [], 0
        text = text.strip()
        # 'c' characters (in an expression: one character)
        text = re.sub(r"'(.)'", lambda m: str(ord(m.group(1))), text)
        text = NUM.sub(lambda m: str(number(m.group(1))), text)

        def bit(m):
            base, b = m.group(1), int(m.group(2))
            if re.fullmatch(r"\d+", base):
                v = int(base)
            else:
                name = base.upper()
                v = self.values.get(name, self.pre.get(name))
                if v is None:
                    raise Error(f"{base}.{b}: {base} has no known value")
                if name not in self.defined:
                    self.used.add(name)
            if 0x20 <= v <= 0x2F:
                return str((v - 0x20) * 8 + b)
            if v >= 0x80 and v % 8 == 0:
                return str(v + b)
            raise Error(f"{base}.{b} is not bit-addressable")
        text = re.sub(r"\b([A-Za-z_?][\w?]*|\d+)\.([0-7])\b", bit, text)

        def word(m):
            w = m.group(0)
            u = w.upper()
            if w.lower() in REGS:
                return w.lower()
            if u in self.aliases:
                return self.aliases[u]
            if u in OPS:
                return f" {OPS[u]} "
            if u in ("HIGH", "LOW"):
                return u  # handled below
            if u not in self.defined:
                self.used.add(u)
            return sym(u)
        text = re.sub(r"(?<![\w?])[A-Za-z_?][\w?]*", word, text)
        text = re.sub(r"\bHIGH\s*(\[[^\]]*\]|\([^)]*\)|[\w.]+)", r"[[\1] >> 8] & 255", text)
        text = re.sub(r"\bLOW\s*(\[[^\]]*\]|\([^)]*\)|[\w.]+)", r"[\1] & 255", text)
        text = re.sub(r"(?<![\w.])\$(?![\w])", ".", text)
        return text.replace("(", "[").replace(")", "]")

    def define(self, name, value):
        name = name.upper()
        if value.strip().lower() in REGS:
            # NAME EQU R7: a name for a register, not a value
            self.aliases[name] = value.strip().lower()
            self.defined.add(name)
            self.used.discard(name)
            return
        self.defined.add(name)
        self.used.discard(name)
        try:
            self.values[name] = self.const(value)
        except Error:
            pass
        self.area().append(f"{sym(name)} = {self.expr(value)}")

    # macros: NAME MACRO p,..., LOCAL, EXITM, ENDM; REPT n; IRP p,<a,b>; IRPC p,chars
    def macro_start(self, t):
        m = re.match(r"^([A-Za-z_?][\w?]*)\s+MACRO\b\s*(.*)$", t, re.I)
        if m:
            params = [a.strip().upper() for a in split_args(m.group(2))] if m.group(2) else []
            self.rec = ["MACRO", (m.group(1).upper(), params), [], 0]
            return True
        m = re.match(r"^(REPT|IRPC|IRP)\b\s*(.*)$", t, re.I)
        if m:
            self.rec = [m.group(1).upper(), m.group(2), [], 0]
            return True
        return False

    def record(self, s, t):
        kind, head, body, depth = self.rec
        u = t.upper()
        if re.match(r"^(?:[A-Za-z_?][\w?]*\s+MACRO|REPT|IRPC|IRP)\b", u):
            self.rec[3] += 1
        elif re.match(r"^ENDM\b", u):
            if depth:
                self.rec[3] -= 1
            else:
                self.rec = None
                if kind == "MACRO":
                    self.macros[head[0]] = (head[1], body)
                elif kind == "REPT":
                    for _ in range(self.value(head)):
                        self.expand([], body, [])
                else:
                    a = macro_args(head)
                    if len(a) < 2:
                        raise Error(f"{kind} needs a parameter and a list")
                    items = a[1:]
                    if kind == "IRP":
                        lst = ",".join(items).strip()
                        items = macro_args(lst) if lst.strip() else []
                    else:
                        items = list(",".join(items))
                    for it in items:
                        self.expand([a[0].strip().upper()], body, [it])
                return
        body.append(s)

    def value(self, text):
        try:
            return self.const(text)
        except Error:
            raise Error(f"REPT count {text.strip()!r} must be a constant")

    def expand(self, params, body, args):
        if self.depth > 50:
            raise Error("macro expansion nests too deep")
        if len(args) > len(params):
            raise Error(f"too many macro arguments: expected at most {len(params)}, got {len(args)}")
        sub = {}
        for i, p in enumerate(params):
            sub[p] = args[i] if i < len(args) else ""
        lines = body
        local = strip_comment(lines[0]) if lines else ""
        if re.match(r"^\s*LOCAL\b", local, re.I):
            for name in split_args(re.sub(r"^\s*LOCAL\b", "", local, flags=re.I)):
                self.nlocal += 1
                sub[name.strip().upper()] = f"??M{self.nlocal:04d}"
            lines = lines[1:]
        conds = len(self.cond)
        self.depth += 1
        try:
            for raw in lines:
                text = substitute_macro(raw, sub)
                if re.fullmatch(r"\s*EXITM\s*", text, re.I) and self.rec is None and \
                        all(a for a, _ in self.cond):
                    break
                self.line(text)
        finally:
            self.depth -= 1
            del self.cond[conds:]

    def line(self, raw):
        if self.ended:
            return
        if self.rec is not None:
            # Keep body text until expansion: a later macro call may contain
            # a literal semicolon inside <...>, which is not commentary.
            self.record(raw.rstrip(), strip_comment(raw).strip())
            return
        unlabeled = re.sub(r"^\s*[A-Za-z_?][\w?]*:\s*", "", raw)
        words = unlabeled.split()
        head = words[0].upper() if words else ""
        s = strip_comment(raw, head in self.macros or head in ("IRP", "IRPC")).rstrip()
        t = s.strip()
        if not t:
            return
        head = t.split()[0].upper()
        cpp = {"#IF": "IF", "#IFDEF": "IFDEF", "#IFNDEF": "IFNDEF", "#ELIF": "ELSEIF",
               "#ELSE": "ELSE", "#ENDIF": "ENDIF"}
        if head in cpp:                  # A51 also takes the C preprocessor's forms
            t = cpp[head] + t[len(head):]
            head = cpp[head]
        if head in ("IF", "IFDEF", "IFNDEF", "ELSEIF", "ELSE", "ENDIF"):
            rest = t[len(head):].strip()
            if head in ("IF", "IFDEF", "IFNDEF"):
                outer = all(a for a, _ in self.cond)
                if not outer:
                    val = False
                elif head == "IF":
                    val = self.condition(rest)
                else:
                    known = sym(rest) in {sym(n) for n in self.defined}
                    val = known if head == "IFDEF" else not known
                self.cond.append((outer and val, outer and val))
            elif not self.cond:
                raise Error(f"{head} without IF")
            elif head == "ENDIF":
                self.cond.pop()
            else:
                active, taken = self.cond[-1]
                outer = all(a for a, _ in self.cond[:-1])
                val = (self.condition(rest) if head == "ELSEIF" else True) and outer and not taken
                self.cond[-1] = (val, taken or val)
            return
        if not all(a for a, _ in self.cond):
            return
        if self.macro_start(t):
            return
        if t.startswith("$"):
            ctl = t[1:].split()[0].split("(")[0].upper()
            if ctl in ("INCLUDE", "MOD51", "MOD52", "NOMOD51", "NOMOD", "NOLIST", "LIST",
                       "NOPAGING", "PAGING", "TITLE", "PAGELENGTH", "PAGEWIDTH", "NOSYMBOLS",
                       "SYMBOLS", "EJECT", "DEBUG", "NODEBUG", "NOPRINT", "PRINT", "XREF",
                       "NOXREF", "NOTABS", "NOMACRO", "GEN", "NOGEN", "GENONLY", "SAVE",
                       "RESTORE", "DATE", "NOCOND", "COND", "CONDONLY", "NOBUILTIN"):
                return
            raise Error(f"unsupported control {t.split()[0]}")
        m = re.match(r"^(?:SBIT|sbit)\s+([A-Za-z_?][\w?]*)\s*=\s*(.+?)\^\s*([0-7])$", t)
        if m:
            name, base, b = m.group(1), m.group(2).strip(), m.group(3)
            self.define(name, f"{base}.{b}")
            return
        m = SEGDEF.match(t)
        if m:
            name = m.group(1).upper()
            self.segs[name] = m.group(2).upper()
            self.segsize.setdefault(name, 0)
            self.defined.add(name)
            self.used.discard(name)
            return
        if self.module(t):     # before SYMDEF: "EXTRN CODE (x)" looks like one
            return
        m = SYMDEF.match(t)
        if m:
            self.define(m.group(1), m.group(3))
            return
        m = re.match(r"^([A-Za-z_?][\w?]*):\s*(.*)$", t)
        if m:
            name = m.group(1).upper()
            self.defined.add(name)
            self.used.discard(name)
            if self.dmode:      # a label in a data segment: an address there
                where = self.dmode
                if where[0] == "seg":
                    self.dlabels.append((name, where[1], self.segsize[where[1]]))
                else:
                    self.dlabels.append((name, None, where[2]))
            else:
                self.area().append(f"{sym(name)}:")
            t = m.group(2).strip()
            if not t:
                return
        m = re.match(r"^([A-Za-z_?][\w?]*)(.*)$", t)  # DB'x' has no blank
        word, args = (m.group(1), m.group(2).strip()) if m else (t, "")
        w = word.upper()
        if w in self.macros:
            self.expand(*self.macros[w], macro_args(args))
            return
        if w == "ORG" and self.dmode and self.dmode[0] == "abs":
            self.dmode = ("abs", self.dmode[1], self.const(args))
        elif w == "ORG" and self.dmode:
            raise Error("ORG in a relocatable data segment")
        elif w == "ORG":
            self.line_org(self.const(args))
        elif w == "END":
            self.ended = True
        elif w == "USING":
            pass
        elif w == "DB":
            out = []
            for it in split_args(args):
                if len(it) >= 2 and it[0] == it[-1] and it[0] in "'\"" and \
                        (len(it) != 3 or it[0] == '"'):
                    q = it[0]
                    out += [str(ord(c)) for c in it[1:-1].replace(q + q, q)]
                else:
                    out.append(self.expr(it))
            self.area().append("\t.data1 " + ", ".join(out))
        elif w == "DW":
            for it in split_args(args):
                self.area().append(f"\t.dw {self.expr(it)}")
        elif w in ("DS", "DBIT") and self.dmode:
            n = self.const(args)
            if self.dmode[0] == "seg":
                self.segsize[self.dmode[1]] += n
            else:
                self.dmode = (self.dmode[0], self.dmode[1], self.dmode[2] + n)
        elif self.dmode:
            raise Error(f"{word} in a data segment")
        elif w == "DS":
            self.area().append(f"\t.space {self.expr(args)}")
        elif w in ("JMP", "CALL") and not args.upper().startswith("@"):
            target = args.strip().upper()
            if target == "$":   # here: already known, so backward
                target = f"??H{len(self.generic):04d}"
                self.area().append(f"{sym(target)}:")
                self.defined.add(target)
                args = target
            if target in self.defined:
                # Backward: ASEM-51 takes the shortest form that reaches the
                # target; build() decides once the addresses are known.
                self.generic.append((w, target, self.expr(args)))
                self.area().append(f"@G{len(self.generic) - 1}")
            else:
                self.area().append(f"\t{'ljmp' if w == 'JMP' else 'lcall'} {self.expr(args)}")
        elif w.startswith(".") or w in ("MACRO", "ENDM", "#DEFINE", "SEGMENT"):
            raise Error(f"unsupported directive {word}")
        else:
            parts = [self.expr(a) for a in split_args(args)] if args else []
            # A numeric target of a relative branch (or AJMP/ACALL) is an
            # address in this program: made relative to its start, so that
            # the assembler measures the distance instead of widening the
            # branch to an absolute LJMP.
            if parts and word.lower() in BRANCHES and re.fullmatch(r"\d+", parts[-1]):
                parts[-1] = f"[.Lorg0 + {int(parts[-1])}]"
            fixed = relative(word.lower(), parts)
            if fixed:
                self.area().append(fixed)
                return
            ops = ", ".join(parts)
            self.area().append(f"\t{word.lower()} {ops}".rstrip())

    def module(self, t):
        """Directives of relocatable modules; True if t was one."""
        word, _, args = t.partition(" ")
        w, args = word.upper(), args.strip()
        if w in ("NAME", "USING"):
            return True
        if w == "PUBLIC":
            self.publics += [a.strip().upper() for a in args.split(",") if a.strip()]
            return True
        if w == "EXTRN":
            # EXTRN CODE (a, b), DATA (c)
            for names in re.findall(r"\(([^)]*)\)", args):
                for n in names.split(","):
                    n = n.strip().upper()
                    if n:
                        self.externs.add(n)
                        self.defined.add(n)
                        self.used.discard(n)
            return True
        if w == "RSEG":
            name = args.upper()
            if name not in self.segs:
                raise Error(f"RSEG {args}: no such SEGMENT")
            if self.segs[name] == "CODE":
                self.dmode = None
                self.areas.append((None, [f"{sym(name)}:"]))   # placed after the ORG areas
            else:
                self.dmode = ("seg", name)
            return True
        if w in ("CSEG", "DSEG", "ISEG", "BSEG", "XSEG"):
            m = re.match(r"^AT\s+(.+)$", args, re.I)
            at = self.const(m.group(1)) if m else None
            if self.dmode and self.dmode[0] == "abs":   # each space keeps its counter
                self.counters[self.dmode[1]] = self.dmode[2]
            if w == "CSEG":
                self.dmode = None
                if at is not None:
                    self.line_org(at)
            else:
                self.dmode = ("abs", w, self.counters.get(w, 0) if at is None else at)
            return True
        return False

    def line_org(self, org):
        if self.areas and not self.areas[-1][1] and len(self.areas) == 1:
            self.areas[-1] = (org, [])
        else:
            self.areas.append((org, []))

    def condition(self, text):
        """The value of an IF expression (Keil A51 operators)."""
        e = text
        for a, b in (("<>", " != "), (">=", " >= "), ("<=", " <= ")):
            e = e.replace(a, b)
        e = re.sub(r"(?<![!<>=])=(?!=)", " == ", e)
        e = re.sub(r"\b(EQ|NE|LT|LE|GT|GE)\b", lambda m: {"EQ": "==", "NE": "!=", "LT": "<",
                   "LE": "<=", "GT": ">", "GE": ">="}[m.group(1).upper()], e, flags=re.I)
        try:
            return bool(self.const(e))
        except Error:
            raise Error(f"IF needs a constant condition: {text}")

    def const(self, text):
        cmp = {"==": " == ", "!=": " != ", ">=": " >= ", "<=": " <= "}
        keep = re.findall(r"==|!=|>=|<=", text)
        e = self.expr(re.sub(r"==|!=|>=|<=", " @CMP@ ", text))
        for op in keep:
            e = e.replace("@CMP@", cmp[op], 1)
        known = {sym(k): v for k, v in {**self.pre, **self.values}.items()}
        e = re.sub(r"(?<![\w])[A-Z_][\w]*", lambda m: str(known.get(m.group(0), m.group(0))), e)
        try:
            return int(eval(e.replace("[", "(").replace("]", ")"), {"__builtins__": {}}, {}))
        except Exception:
            raise Error(f"not a constant: {text}")

    def form(self, k, f):
        """Generic JMP/CALL number k as form f: s(hort), a(bsolute 11-bit), l(ong)."""
        kind, _, e = self.generic[k]
        if f == "s":
            return relative("sjmp", [e])
        if f == "a":
            return f"\t{'ajmp' if kind == 'JMP' else 'acall'} {e}"
        return f"\t{'ljmp' if kind == 'JMP' else 'lcall'} {e}"

    def data_symbols(self):
        """Addresses of data segments and their labels, as a linker would
        place them: DATA from 08H (after register bank 0), IDATA after the
        DATA segments, BIT from bit address 0, XDATA from 0."""
        base, nxt = {}, {"DATA": 0x08, "BIT": 0, "XDATA": 0}
        for space in ("DATA", "IDATA", "BIT", "XDATA"):
            for name, typ in self.segs.items():
                if typ != space:
                    continue
                key = "DATA" if typ == "IDATA" else typ
                base[name] = nxt[key]
                nxt[key] += self.segsize[name]
        out = {name: base[name] for name in base}
        for name, seg, off in self.dlabels:
            out[name] = base[seg] + off if seg else off
        return out

    def source(self, pads, forms=()):
        out = [".sect .text", ".sect .rom", ".sect .data", ".sect .bss", ".sect .text"]
        for name in sorted(self.used - self.defined):
            if name in self.pre:
                out.insert(0, f"{sym(name)} = {self.pre[name]}")
        for name, value in sorted(self.data_symbols().items()):
            out.insert(0, f"{sym(name)} = {value}")
        for name in sorted(self.externs):
            out.insert(0, f".extern {sym(name)}")
        for name in self.publics:
            if name in self.defined and name not in self.externs:
                out.append(f".define {sym(name)}")
        org0 = self.areas[0][0] if self.areas and self.areas[0][0] is not None else 0
        for i, (org, lines) in enumerate(self.areas):
            if i and org is not None:
                out.append(f"\t.space {pads[i]}")
            out.append(f".Larea{i}:")
            if i == 0:
                # address 0 of the program, as a label of this section
                out.append(f".Lorg0 = .Larea0 - {org0}")
            for line in lines:
                m = re.fullmatch(r"@G(\d+)", line)
                if m:
                    k = int(m.group(1))
                    out += [f".Lg{k}:", self.form(k, forms[k] if forms else "l")]
                else:
                    out.append(line)
        return "\n".join(out) + "\n"


def convert(text):
    c = Converter()
    for n, raw in enumerate(text.splitlines(), 1):
        try:
            c.line(raw)
        except Error as e:
            raise Error(f"line {n}: {e}")
    if c.rec is not None:
        raise Error(f"unterminated {c.rec[0]} block: missing ENDM")
    if c.cond:
        raise Error("unterminated IF block: missing ENDIF")
    if not c.areas:
        c.areas.append((0, []))
    return c


def run(cmd, cwd):
    r = subprocess.run([str(x) for x in cmd], cwd=cwd, capture_output=True, text=True)
    if r.returncode != 0:
        raise Error((r.stdout + r.stderr).strip()[-300:])
    return r.stdout


def build(conv, staging, plat, work):
    """Assemble and link, padding the areas to their ORGs -> a.out path."""
    as_, led, anm = staging / f"lib/ack/{plat}/as", staging / "lib/ack/em_led", staging / "bin/anm"
    # Areas are independent: lay them out in address order; relocatable
    # code segments (no ORG) after them.
    conv.areas.sort(key=lambda a: (a[0] is None, a[0] or 0))
    orgs = [o for o, _ in conv.areas]
    pads = [0] * len(orgs)
    if conv.externs:
        # A module with external references is assembled, not linked: it
        # becomes an image only together with the code that defines them.
        (work / "a.s").write_text(conv.source(pads, ["l"] * len(conv.generic)))
        run([as_, "-o", "a.o", "a.s"], work)
        raise Unlinked(work / "a.o", sorted(conv.externs))
    forms = ["l"] * len(conv.generic)
    for _ in range(40):
        (work / "a.s").write_text(conv.source(pads, forms))
        run([as_, "-o", "a.o", "a.s"], work)
        run([led, f"-b0:0x{(orgs[0] or 0):x}", "-o", "a.out", "a.o"], work)
        where, sym = {}, {}
        for line in run([anm, "a.out"], work).splitlines():
            f = line.split()
            if len(f) < 4:
                continue
            sym.setdefault(f[3], int(f[0], 16))
            m = re.fullmatch(r"\.Larea(\d+)", f[3])
            if m:
                where[int(m.group(1))] = int(f[0], 16)
        # Backward generic JMP/CALL, as ASEM-51 decides them: SJMP if the
        # target is in range, else AJMP (ACALL) in the same 2 KB page, else
        # LJMP (LCALL). Each depends only on code before it, so this settles.
        new_forms = list(forms)
        for k, (kind, label, _) in enumerate(conv.generic):
            site, t = sym.get(f".Lg{k}"), sym.get(label.replace("?", "_Q"))  # as sym() names it
            if site is None or t is None:
                continue  # a target that is not a plain label: LJMP/LCALL
            nxt = site + 2
            if kind == "JMP" and -128 <= t - nxt <= 127:
                new_forms[k] = "s"
            elif (nxt & 0xF800) == (t & 0xF800):
                new_forms[k] = "a"
            else:
                new_forms[k] = "l"
        # Correct the gaps in order: changing one moves every later area.
        new = list(pads)
        shift = 0
        for i in range(1, len(orgs)):
            if orgs[i] is None:
                continue  # relocatable code: wherever it lands
            delta = orgs[i] - (where[i] + shift)
            new[i] = pads[i] + delta
            shift += delta
            if new[i] < 0:
                raise Error(f"the code before ORG 0x{orgs[i]:04X} runs past it")
        if new == pads and new_forms == forms:
            return work / "a.out"
        pads, forms = new, new_forms
    raise Error("the ORG padding and generic jumps did not settle")


def main():
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("source", type=Path)
    p.add_argument("-o", "--output", type=Path, required=True)
    p.add_argument("--staging", type=Path, required=True)
    p.add_argument("--plat", default="stc12")
    p.add_argument("--keep", type=Path, help="keep the converted source and objects here")
    args = p.parse_args()
    try:
        conv = convert(args.source.read_text(errors="replace"))
        with tempfile.TemporaryDirectory() as tmp:
            work = (args.keep or Path(tmp)).resolve()
            work.mkdir(parents=True, exist_ok=True)
            try:
                aout = build(conv, args.staging.resolve(), args.plat, work)
            except Unlinked as u:
                obj = args.output.resolve().with_suffix(".o")
                obj.write_bytes(u.obj.read_bytes())
                print(f"asm51toack: {args.source.name}: assembled to {obj.name}; "
                      f"external {', '.join(u.names)} to be linked", file=sys.stderr)
                sys.exit(3)
            run([sys.executable, "-I", ROOT / "scripts/i51-aout2ihx.py", aout,
                 args.output.resolve()], work)
    except Error as e:
        sys.exit(f"asm51toack: {args.source.name}: {e}")


if __name__ == "__main__":
    main()
