#!/usr/bin/env python3
"""Split an i51 runtime source into one object per routine (I51-PLAN M3.9).

led takes whole members from a library, so a file holding twenty routines
costs all twenty to a program that uses one. This cuts a source before
each routine it exports (.define), where the code before cannot fall
through: the last instruction is an unconditional jump or return, or the
section holds no code. Each piece gets the file's preamble (#include,
.sect lines, equates) and exports the labels it defines that the original
exported or that another piece of the same file uses.

    split.py <source.s> <out-prefix> <count>
                                       writes <out-prefix>N.s, N = 0 .. count-1
    split.py --count <source.s>        prints the number of pieces
"""
import re
import sys

LABEL = re.compile(r"^([.A-Za-z_][\w.]*):")
EQUATE = re.compile(r"^\s*[.A-Za-z_][\w.]*\s*=")
SECT = re.compile(r"^\s*\.sect\s+(\S+)")
DEFINE = re.compile(r"^\s*\.define\s+(.*)")
NAME = re.compile(r"[.A-Za-z_][\w.]*")
FINAL = re.compile(r"^\s*(ret|reti|ljmp|sjmp|ajmp|jmp)\b", re.I)
# Branches with an 8-bit or 11-bit target, which must stay in one object.
SHORT = re.compile(r"^\s*(sjmp|ajmp|acall|jz|jnz|jc|jnc|jb|jnb|jbc|cjne|djnz)\b", re.I)


def code(line):
    """The line without its comment, stripped."""
    return line.split("!", 1)[0].strip()


def split(lines):
    exported = set()
    for l in lines:
        m = DEFINE.match(l)
        if m:
            exported |= {n.strip() for n in m.group(1).split(",") if n.strip()}

    # A label reached by a long call or jump may start a piece too: such a
    # branch works across objects, and an internal helper (.shift2, .neg67)
    # otherwise rides along with whatever routine precedes it, linking it
    # -- and everything it calls -- into programs that never use it.
    defined_here = {LABEL.match(l).group(1) for l in lines if LABEL.match(l)}
    for l in lines:
        m = re.match(r"^\s*(?:[.\w]+:\s*)?(lcall|ljmp)\s+([.A-Za-z_][\w.]*)", code(l))
        if m and m.group(2) in defined_here:
            exported.add(m.group(2))

    first = next((i for i, l in enumerate(lines) if LABEL.match(l)), len(lines))
    preamble = [l for l in lines[:first] if not DEFINE.match(l)]
    preamble += [l for l in lines[first:] if EQUATE.match(l)]
    sect = ".text"
    for l in lines[:first]:
        m = SECT.match(l)
        if m:
            sect = m.group(1)

    pieces = [[sect, []]]
    last = None  # the last instruction seen, for the fall-through test
    for l in lines[first:]:
        if DEFINE.match(l) or EQUATE.match(l):
            continue
        m = LABEL.match(l)
        if (m and m.group(1) in exported and pieces[-1][1]
                and (sect != ".text" or (last and FINAL.match(last)))):
            pieces.append([sect, []])
        s = SECT.match(l)
        if s:
            sect = s.group(1)
        c = code(l)
        if c.startswith("#") or sect != ".text":
            pass  # #ifdef/#else/#endif: both branches end alike (cwin.s);
            # data between routines does not end the code before it
        elif c and not LABEL.match(l) and not s:
            last = c
        elif LABEL.match(l) and code(l[LABEL.match(l).end():]):
            last = code(l[LABEL.match(l).end():])
        pieces[-1][1].append(l)

    pieces = join_short(pieces)
    defined = []
    for _, body in pieces:
        defined.append({LABEL.match(l).group(1) for l in body if LABEL.match(l)})
    used = []
    for _, body in pieces:
        names = set()
        for l in body:
            c = code(l)
            m = LABEL.match(c)
            if m:
                c = c[m.end():]
            names |= set(NAME.findall(c))
        used.append(names)

    out = []
    for i, (start, body) in enumerate(pieces):
        others = set().union(*(used[j] for j in range(len(pieces)) if j != i))
        export = sorted(n for n in defined[i] if n in exported or n in others)
        text = preamble + [f".sect {start}"]
        if export:
            text.append(".define " + ", ".join(export))
        out.append("\n".join(text + body) + "\n")
    return out


def join_short(pieces):
    """Merge the pieces between a short branch and its target. An SJMP to
    a piece that is not next to its own becomes an LJMP instead: one byte
    more, but it works across objects, so what lies in between is not
    linked along. (Into the next or previous piece, merging costs less.)"""
    where = {}
    for i, (_, body) in enumerate(pieces):
        for l in body:
            m = LABEL.match(l)
            if m:
                where[m.group(1)] = i
    for i, (_, body) in enumerate(pieces):
        for k, l in enumerate(body):
            c = code(l)
            m = LABEL.match(c)
            if m:
                c = code(c[m.end():])
            if not c or c.split()[0].lower() != "sjmp":
                continue
            j = where.get(c.split()[-1])
            if j is not None and abs(i - j) > 1:
                body[k] = re.sub(r"\bsjmp\b", "ljmp", l, count=1, flags=re.I)
    while True:
        where = {}
        for i, (_, body) in enumerate(pieces):
            for l in body:
                m = LABEL.match(l)
                if m:
                    where[m.group(1)] = i
        span = None
        for i, (_, body) in enumerate(pieces):
            for l in body:
                c = code(l)
                m = LABEL.match(c)
                if m:
                    c = code(c[m.end():])
                if not SHORT.match(c):
                    continue
                target = c.split(",")[-1].split()[-1]
                j = where.get(target)
                if j is not None and j != i:
                    span = (min(i, j), max(i, j))
                    break
            if span:
                break
        if not span:
            return pieces
        a, b = span
        merged = [pieces[a][0], sum((pieces[k][1] for k in range(a, b + 1)), [])]
        pieces = pieces[:a] + [merged] + pieces[b + 1:]


def main():
    if sys.argv[1] == "--count":
        print(len(split(open(sys.argv[2]).read().splitlines())))
        return
    pieces = split(open(sys.argv[1]).read().splitlines())
    if len(pieces) != int(sys.argv[3]):
        # build.py counted the pieces when the build was configured.
        sys.exit(f"{sys.argv[1]}: {len(pieces)} pieces, the build expects {sys.argv[3]}; "
                 "the source changed since configuring: delete $(OBJ)/build.ninja and rebuild")
    for i, piece in enumerate(pieces):
        with open(f"{sys.argv[2]}{i}.s", "w") as f:
            f.write(piece)


if __name__ == "__main__":
    main()
