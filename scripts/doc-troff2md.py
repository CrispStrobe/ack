#!/usr/bin/env python3
"""Convert ACK's troff -ms white papers (doc/*.doc, doc/<paper>/...) to Markdown.

There is no groff on the build hosts this documentation work runs on, pandoc
has no ms reader, and `mandoc` only knows man/mdoc.  This converter therefore
implements the subset of -ms, tbl and font/character escapes the ACK papers
actually use.  It is deliberately deterministic: the same input always gives
the same output, and the paper manifest below fixes the chapter order that the
original `proto.make` files used.

    python3 scripts/doc-troff2md.py --all        # regenerate doc/papers/
    python3 scripts/doc-troff2md.py FILE...      # convert to stdout

Driven by scripts/doc-papers.py, which adds the "Status in this fork" box.
"""

from __future__ import annotations

import os
import re
import sys
import textwrap

# Character escapes: \(xx and friends.
CHARS = {
    "bu": "\u2022", "em": "\u2014", "en": "\u2013", "mi": "\u2212",
    "hy": "-", "co": "\u00a9", "rg": "\u00ae", "tm": "\u2122",
    "lq": "\u201c", "rq": "\u201d", "oq": "\u2018", "cq": "\u2019",
    "aq": "'", "dq": '"', "ga": "`", "aa": "'", "pl": "+", "eq": "=",
    "mu": "\u00d7", "di": "\u00f7", "**": "*", "<=": "\u2264", ">=": "\u2265",
    "!=": "\u2260", "->": "\u2192", "<-": "\u2190", "fo": "\u2190",
    "if": "\u221e", "sr": "\u221a", "no": "\u00ac", "ap": "\u2248",
    "==": "\u2261", "pt": "\u221d", "ls": "\u2018", "rs": "\u2019",
    "sc": "\u00a7", "de": "\u00b0", "dg": "\u2020", "dd": "\u2021",
    "ct": "\u00a2", "Po": "\u00a3", "Ye": "\u00a5", "eu": "\u20ac",
    "fm": "'", "sl": "/", "rs ": "",
}

STRINGS = {
    "lq": "\u201c", "rq": "\u201d", "oq": "\u2018", "cq": "\u2019",
    "aq": "'", "dq": '"', "R": "\u00ae", "Tm": "\u2122", "S": "\u00a7",
}

FONTS = {
    "B": "**", "HB": "**", "BI": "***", "3": "***", "I": "*", "2": "*",
    "CW": "`", "CR": "`", "CB": "`", "C": "`", "1": None, "R": None,
    "P": None, "4": None, "": None,
}

NOARG_REQUESTS = {
    "sp", "br", "ne", "bp", "nr", "ds", "rm", "rn", "if", "ie", "el", "wh",
    "ta", "ll", "in", "ti", "ad", "na", "hy", "ps", "vs", "ft", "tr", "so",
    "po", "pl", "lc", "uc", "mk", "rt", "lt", "hw", "hcode", "af", "ev",
    "pn", "tl", "pm", "cc", "c2", "ec", "eo", "pl", "vm", "sv", "os", "aV",
    "sy", "ul", "cu", "bd", "cs", "fp", "fs", "fc", "lg", "nh", "hys",
    "mc", "ce", "lc", "char", "fspecial", "open", "close", "nx", "rd",
    "shift", "am", "ami", "dei", "rd", "pso", "pi", "cf", "lds", "tm", "ab",
}

# Requests whose arguments are the payload text, not formatting parameters.
TEXT_REQUESTS = {"TL", "AU", "AI", "ND", "AB", "SH", "NH", "CH", "MS", "BX"}


def parse_font(s, i):
    """s[i] is the character after '\\f'.  Return (fontname, next index)."""
    if i >= len(s):
        return "", i
    if s[i] == "[":
        j = s.find("]", i)
        if j < 0:
            return "", i + 1
        return s[i + 1:j], j + 1
    if s[i] == "(":
        return s[i + 1:i + 3], i + 3
    return s[i], i + 1


def inline(s):
    """Convert a troff text line to Markdown inline markup."""
    out = []
    stack = []

    def close_all():
        while stack:
            out.append(stack.pop())

    i = 0
    n = len(s)
    while i < n:
        c = s[i]
        if c != "\\":
            out.append(c)
            i += 1
            continue
        if i + 1 >= n:
            break
        e = s[i + 1]
        if e == "f":
            font, i = parse_font(s, i + 2)
            marker = FONTS.get(font, None)
            close_all()
            if marker:
                stack.append(marker)
                out.append(marker)
        elif e == "(":
            out.append(CHARS.get(s[i + 2:i + 4], ""))
            i += 4
        elif e == "*":
            if i + 2 < n and s[i + 2] == "(":
                out.append(STRINGS.get(s[i + 3:i + 5], ""))
                i += 5
            elif i + 2 < n and s[i + 2] == "[":
                j = s.find("]", i + 2)
                out.append(STRINGS.get(s[i + 3:j], ""))
                i = j + 1
            else:
                out.append(STRINGS.get(s[i + 2:i + 3], ""))
                i += 3
        elif e == "-":
            out.append("-")
            i += 2
        elif e in "&|^%":
            i += 2
        elif e in "s":  # size
            j = i + 2
            while j < n and s[j] in "+-\u00b1":
                j += 1
            while j < n and (s[j].isdigit() or s[j] == "'"):
                j += 1
            if j + 1 < n and s[j] == "'" and s[j - 1] == "'":
            # \s'2' form
                pass
            i = max(j, i + 2)
        elif e in "vh":  # horizontal/vertical motion
            if i + 2 < n and s[i + 2] == "'":
                j = s.find("'", i + 3)
                i = j + 1 if j > 0 else n
            else:
                i += 2
        elif e == '"':
            break  # comment to end of line
        elif e == "\\":
            out.append("\\")
            i += 2
        elif e == "e":
            out.append("\\")
            i += 2
        elif e in "$*}n{}!":
            i += 2
        elif e == "c":
            i += 2
            while i < n and s[i] in "C":
                i += 1
        elif e.isdigit() or e in "0123456789":
            i += 2
        else:
            out.append(e)
            i += 2
    close_all()
    return "".join(out)


def clean(line):
    """Inline conversion plus whitespace tidy for regular text."""
    t = inline(line)
    t = t.replace("\u00a0", " ")
    t = re.sub(r"[ \t]+", " ", t)
    return t.strip()


def strip_comment(line):
    m = re.search(r'(?<!\\)"', line)
    if m and line.startswith("."):
        return line[:m.start()]
    return line


def textwrap_lines(text, width):
    return textwrap.wrap(text, width=width) or [text]


def plain(text):
    """Drop inline markup for headings and titles."""
    return text.replace("**", "").replace("`", "").replace("*", "").strip()


class Converter:
    def __init__(self):
        self.blocks = []      # finished blocks
        self.para = []        # current paragraph lines
        self.para_prefix = ""  # bullet/tag prefix for the next paragraph
        self.depth = 0        # .RS nesting
        self.newline = True   # start a new logical line on the next text
        self.title = None
        self.authors = []
        self.affil = []
        self.date = None
        self.abstract = []
        self.run_font = None  # font request that applies to following lines
        self.tilde_space = False  # document does .tr ~ (tilde typeset as space)
        self.tbl_depth = 0

    # -- block helpers ----------------------------------------------------
    def flush(self):
        if not self.para:
            return
        text = inline("\n".join(self.para))
        lines = [re.sub(r"[ \t]+", " ", ln).strip() for ln in text.split("\n")]
        text = "\n".join(lines).strip()
        if text:
            prefix = self.para_prefix
            if prefix:
                lines[0] = prefix + lines[0]
                cont = " " * len(prefix)
                for k in range(1, len(lines)):
                    lines[k] = cont + lines[k]
            self.blocks.append("\n".join(lines).rstrip())
        self.para = []
        self.para_prefix = ""
        self.newline = True

    def add_block(self, text):
        self.flush()
        self.blocks.append(text)

    def add_text(self, line):
        if not line.strip():
            return
        if self.tilde_space:
            line = line.replace("~", " ")
        if self.run_font:
            line = "\\f" + self.run_font + line + "\\fR"
        if self.para and not self.newline:
            self.para[-1] += " " + line
        else:
            self.para.append(line)
        self.newline = False

    def heading(self, level, text):
        self.flush()
        text = plain(clean(text))
        if text:
            self.blocks.append("#" * max(1, min(level, 6)) + " " + text)

    # -- table ------------------------------------------------------------
    def table(self, rows, sep=None):
        grid = []
        for raw in rows:
            st = raw.strip()
            if not st:
                continue
            if st.startswith(".") or st in ("T{", "T}", "TH"):
                continue
            if set(raw.strip()) <= set("_=- "):
                continue
            if sep:
                cells = raw.split(sep)
            else:
                cells = re.split(r"\s{2,}|\t", raw.strip())
            grid.append([clean(c) for c in cells])
        if any("T{" in r for r in rows):
            # tbl multi-line cells (T{ ... T}): keep the cell text verbatim
            keep = []
            for r in rows:
                st = r.strip()
                if re.match(r"^\.(sp|nf|fi|TH|br|ne)\b", st) or st in ("=", "_"):
                    continue
                if not st:
                    continue
                keep.append(r.replace("T{", "").replace("T}", "\t").rstrip())
            fence = "```"
            self.add_block(fence + "\n" + "\n".join(keep) + "\n" + fence)
            return
        if not grid:
            return
        width = max(len(r) for r in grid)
        grid = [r + [""] * (width - len(r)) for r in grid]
        header = grid[0]
        body = grid[1:]
        esc = lambda c: c.replace("|", "\\|")
        lines = ["| " + " | ".join(esc(c) for c in header) + " |",
                 "|" + "|".join([" --- "] * width) + "|"]
        for r in body:
            lines.append("| " + " | ".join(esc(c) for c in r) + " |")
        self.add_block("\n".join(lines))

    # -- main loop --------------------------------------------------------
    def convert_text(self, text):
        lines = text.splitlines()
        i = 0
        n = len(lines)
        while i < n:
            line = lines[i]
            if not line.strip():
                i += 1
                continue
            if line.strip() == ".tr ~":
                self.tilde_space = True
                i += 1
                continue
            if line.startswith(".") or line.startswith("'"):
                req, _, rest = line[1:].partition(" ")
                if not _ and rest == "":
                    req, rest = line[1:], ""
                req = req.strip()
                rest = strip_comment(rest.strip())
                if len(rest) >= 2 and rest[0] == '"' and rest[-1] == '"':
                    rest = rest[1:-1].strip()
                handler = getattr(self, "r_" + req, None)
                if handler is None:
                    handler = getattr(self, "r_" + req.lower(), None)
                if handler is not None:
                    i = handler(rest, lines, i)
                    continue
                i += 1
                continue
            # plain text
            self.add_text(line)
            i += 1
        self.flush()

    # -- request handlers -------------------------------------------------
    def r_rp(self, rest, lines, i):
        return i + 1

    def _run_font(self, font, rest, lines, i):
        """Handle .B/.I/.R with or without an argument."""
        if rest:
            self.run_font = None
            self.add_text("\\f" + font + rest + "\\fR" if font else rest)
            return i + 1
        self.run_font = font
        return i + 1

    def r_b(self, rest, lines, i):
        return self._run_font("B", rest, lines, i)

    def r_bi(self, rest, lines, i):
        return self._run_font("BI", rest, lines, i)

    def r_i(self, rest, lines, i):
        return self._run_font("I", rest, lines, i)

    def r_r(self, rest, lines, i):
        return self._run_font(None, rest, lines, i)

    def r_p(self, rest, lines, i):
        return self._run_font(None, rest, lines, i)

    # -- document-specific macros ----------------------------------------
    def r_ns(self, rest, lines, i):
        """ansi_C.doc defines .NS as a bold 'ANS <clause>:' label."""
        self.flush()
        label = plain(clean(rest))
        if label:
            self.blocks.append("**ANS " + label + ":**")
        return i + 1

    def r_fs(self, rest, lines, i):
        body = []
        j = i + 1
        while j < len(lines) and not lines[j].lstrip().startswith(".FE"):
            body.append(clean(lines[j]))
            j += 1
        if body:
            self.add_block("> " + " ".join(x for x in body if x))
        return j + 1

    def r_er(self, rest, lines, i):
        return i + 1

    # em/macr.nr: numbered section macros P1..P4 and appendix AP
    def _em_heading(self, level, rest, lines, i):
        body, j = self.take_text(rest, lines, i)
        self.heading(level, " ".join(body)) if body else None
        return j

    def r_p1(self, rest, lines, i):
        return self._em_heading(2, rest, lines, i)

    def r_p2(self, rest, lines, i):
        return self._em_heading(3, rest, lines, i)

    def r_p3(self, rest, lines, i):
        return self._em_heading(4, rest, lines, i)

    def r_p4(self, rest, lines, i):
        return self._em_heading(5, rest, lines, i)

    def r_ap(self, rest, lines, i):
        return self._em_heading(2, rest, lines, i)

    def r_qq(self, rest, lines, i):
        self.para_prefix = ""
        self.flush()
        return i + 1

    def r_ux(self, rest, lines, i):
        self.add_text("UNIX")
        return i + 1

    def r_tl(self, rest, lines, i):
        text = self.take_text(rest, lines, i)
        i = text[1]
        t = plain(clean(" ".join(text[0])))
        if self.title is None:
            self.title = t
        else:
            self.heading(2, t)
        return i

    def r_ch(self, rest, lines, i):
        t = clean(rest)
        self.heading(2, t)
        return i + 1

    def r_sh(self, rest, lines, i):
        self.heading(3, rest)
        return i + 1

    def r_nh(self, rest, lines, i):
        parts = rest.split()
        level = 1
        if parts and parts[0].isdigit():
            level = int(parts[0])
            parts = parts[1:]
        text = " ".join(parts)
        if not text:
            body, j = self.take_text("", lines, i)
            text = body[0] if body else ""
            i = j - 1
        self.heading(level + 1, text)
        return i + 1

    def r_au(self, rest, lines, i):
        body, j = self.take_text(rest, lines, i)
        for line in body:
            for name in re.split(r"\s{2,}|,\s*", line.strip()):
                if name.strip():
                    self.authors.append(clean(name.strip()))
        return j

    def r_ai(self, rest, lines, i):
        body, j = self.take_text(rest, lines, i)
        self.affil.extend(clean(x) for x in body if x.strip())
        return j

    def r_nd(self, rest, lines, i):
        self.date = clean(rest) or None
        return i + 1

    def r_ab(self, rest, lines, i):
        body, j = self.take_text(rest, lines, i)
        self.abstract = [x for x in body if x.strip()]
        return j

    def r_ae(self, rest, lines, i):
        return i + 1

    def r_pp(self, rest, lines, i):
        self.para_prefix = ""
        self.flush()
        return i + 1

    r_lp = r_pp
    r_p = r_pp

    def r_qp(self, rest, lines, i):
        self.flush()
        self.para_prefix = "> "
        return i + 1

    def r_ip(self, rest, lines, i):
        self.flush()
        parts = rest.split(None, 1)
        tag = parts[0] if parts else ""
        tag = clean(tag)
        if tag in ("\u2022", "-", "o", "*"):
            tag = ""
        if tag:
            bullet = "  " * self.depth + "- "
            self.para_prefix = bullet + "**" + tag + "** "
        else:
            self.para_prefix = "  " * self.depth + "- "
        return i + 1

    def r_it(self, rest, lines, i):
        return self.r_ip(rest, lines, i)

    def r_rs(self, rest, lines, i):
        self.flush()
        self.depth += 1
        return i + 1

    def r_re(self, rest, lines, i):
        self.flush()
        self.depth = max(0, self.depth - 1)
        return i + 1

    def r_br(self, rest, lines, i):
        self.newline = True
        return i + 1

    def r_sp(self, rest, lines, i):
        return i + 1

    def r_ds(self, rest, lines, i):
        return i + 1

    def r_de(self, rest, lines, i):
        j = i + 1
        while j < len(lines) and not lines[j].startswith(".."):
            j += 1
        return j + 1

    def r_ig(self, rest, lines, i):
        j = i + 1
        while j < len(lines) and not lines[j].startswith(".."):
            j += 1
        return j + 1

    def parse_table(self, lines, j):
        """Parse a tbl table starting after .TS.  Returns (rows, sep, next)."""
        sep = None
        rows = []
        if j < len(lines) and not re.match(r"^[lcrnasp0-9 .|]+\.$", lines[j].strip()):
            m = re.search(r"tab\(([^)]*)\)", lines[j])
            if m:
                sep = m.group(1)
            j += 1
        while j < len(lines) and not lines[j].rstrip().endswith("."):
            m = re.search(r"tab\(([^)]*)\)", lines[j])
            if m:
                sep = m.group(1)
            j += 1
        j += 1
        while j < len(lines) and not lines[j].lstrip().startswith(".TE"):
            rows.append(lines[j])
            j += 1
        return rows, sep, j + 1

    def r_ts(self, rest, lines, i):
        rows, sep, j = self.parse_table(lines, i + 1)
        self.table(rows, sep)
        return j

    def r_eq(self, rest, lines, i):
        return self.literal(lines, i + 1, ".EN", lang="")

    def r_ds_(self, rest, lines, i):  # unreachable, kept for clarity
        return i + 1

    def r_nf(self, rest, lines, i):
        return self.literal(lines, i + 1, ".fi")

    def r_DS(self, rest, lines, i):
        return self.literal(lines, i + 1, ".DE")

    def r_TS(self, rest, lines, i):
        return self.r_ts(rest, lines, i)

    def r_PS(self, rest, lines, i):
        """pic diagram: keep the source in a block, it cannot be rendered."""
        return self.literal(lines, i + 1, ".PE", lang="pic")

    def literal(self, lines, j, end, lang=""):
        """Collect a display (.DS/.DE, .nf/.fi, .EQ/.EN).

        Layout requests are dropped, font requests act on the rest of the
        display, and a tbl table inside the display is emitted as a Markdown
        table between two code blocks.
        """
        segments = []   # ("code", [lines]) or ("table", rows, sep)
        cur = []
        font = None

        def drop_trailing_blanks():
            while cur and not cur[-1].strip():
                cur.pop()

        while j < len(lines) and not lines[j].lstrip().startswith(end):
            raw = lines[j]
            st = raw.strip()
            if st == ".TS":
                drop_trailing_blanks()
                segments.append(("code", cur))
                cur = []
                rows, sep, j = self.parse_table(lines, j + 1)
                segments.append(("table", rows, sep))
                continue
            if re.match(r"^\.(ft|ta|sp|in|ti|ne|bp|ps|vs|ll|ad|na|nf|fi|br|ce)(\s|$)", st):
                j += 1
                continue
            m = re.match(r"^\.(B|I|R|P|BI|CW|CB)(?:\s+(.*))?$", st)
            if m:
                font = {"B": "**", "BI": "***", "I": "*", "CW": "`",
                        "CB": "`"}.get(m.group(1))
                if m.group(2):
                    cur.append(font + m.group(2) + font if font else m.group(2))
                j += 1
                continue
            cur.append(inline(raw))
            j += 1
        drop_trailing_blanks()
        segments.append(("code", cur))
        self.flush()
        for seg in segments:
            if seg[0] == "table":
                rows, sep = seg[1], seg[2]
                self.table(rows, sep)
            else:
                body = seg[1]
                if not any(x.strip() for x in body):
                    continue
                fence = "```"
                while fence in "\n".join(body):
                    fence += "`"
                self.blocks.append(fence + lang + "\n" + "\n".join(body) + "\n" + fence)
        return j + 1

    def r_ce(self, rest, lines, i):
        """Centre up to N following lines (N defaults to 1)."""
        count = 1
        m = re.match(r"^(\d+)\s*(.*)$", rest)
        if m:
            count = int(m.group(1)) or 1
            rest = m.group(2)
        body = []
        if rest.strip():
            body.append(rest)
        j = i + 1
        while len(body) < count and j < len(lines):
            nxt = lines[j]
            if nxt.startswith("."):
                if re.match(r"^\.(sp|bp|ne|in|ti|ps|vs|nr|ll)\b", nxt.strip()):
                    j += 1
                    continue
                break
            if nxt.strip():
                body.append(nxt)
            j += 1
        for line in body:
            self.flush()
            text = plain(clean(line))
            if text:
                self.blocks.append("**" + text + "**")
        return j

    def _ignore(self, rest, lines, i):
        return i + 1

    r_ks = r_ke = r_kf = r_fi = r_ne = r_bp = r_wh = r_ta = r_in = r_ti = \
        r_ad = r_na = r_hy = r_ps = r_vs = r_ft = r_nr = r_tr = r_rm = r_so = \
        r_if = r_ie = r_el = r_po = r_pl = r_pn = r_ul = r_cu = r_bd = r_cs = \
        r_lg = r_mk = r_rt = r_lt = r_hw = r_hcode = r_sy = r_tm = r_af = r_ev = \
        r_pm = r_vm = r_os = r_lc = r_uc = r_ms = r_bx = r_char = r_fspecial = \
        r_open = r_close = r_nx = r_rd = r_shift = r_am = r_cf = r_lds = r_fp = \
        r_fc = r_c2 = r_cc = r_ec = r_eo = r_sv = r_pso = r_pi = \
        r_warn = r_ph_ = r_pa = _ignore

    # -- payload collection ----------------------------------------------
    def take_text(self, rest, lines, i):
        """Collect the payload of a text request.

        A text request may have its payload on the same line or on the
        following lines, until the next request.  ``.br`` splits the payload
        into separate lines (used for title/subtitle pairs).
        """
        parts = []
        if rest:
            parts.append(rest)
        j = i + 1
        while j < len(lines):
            nxt = lines[j]
            if nxt.startswith("."):
                st = nxt.strip()
                if re.match(r"^\.(sp|bp|ne|in|ti|ps|vs|nr|ll)\b", st):
                    j += 1
                    continue
                if st == ".br":
                    parts.append("\n")
                    j += 1
                    continue
                m = re.match(r"^\.(B|I|R|P|BI|RB|CW)(?:\s+(.*))?$", st)
                if m:
                    # font request inside the payload: wrap the rest
                    font, arg = m.group(1), m.group(2) or ""
                    if arg:
                        parts.append("\\f" + font + arg + "\\fR")
                    else:
                        parts.append("\\f" + font)
                    j += 1
                    continue
                break
            if nxt.strip():
                parts.append(nxt)
            j += 1
        body = []
        cur = ""
        for p in parts:
            if p == "\n":
                if cur.strip():
                    body.append(cur)
                cur = ""
            else:
                cur = (cur + " " + p).strip() if cur else p
        if cur.strip():
            body.append(cur)
        return body, j


def convert_file(path):
    with open(path, errors="replace") as f:
        text = f.read()
    c = Converter()
    c.convert_text(text)
    return c


def render(c, chapter_level=1):
    """Render a converted file.  The paper title is the caller's job."""
    out = []
    if c.abstract:
        text = re.sub(r"[ \t]+", " ", inline(" ".join(c.abstract))).strip()
        out.append("\n".join("> " + ln for ln in textwrap_lines(text, 78)))
    for b in c.blocks:
        out.append(b)
    return "\n\n".join(out)


def main(argv):
    if len(argv) < 2:
        print(__doc__)
        return 2
    for path in argv[1:]:
        c = convert_file(path)
        print("<!-- source: %s -->" % path)
        if c.title:
            print("# " + c.title)
        if c.authors:
            print("*" + " · ".join(c.authors) + "*")
        for a in c.affil:
            print(a)
        if c.date:
            print(c.date)
        print()
        print(render(c))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
