#!/usr/bin/env python3
"""Check signed RCK bounds, stack preservation and trap order in the full EM interpreter."""

from em64_runner import MODELS, ODD, finish, prefix, qualify, raw


def vectors(width):
    limit = 1 << (8 * width - 1)
    intervals = [(-limit, limit - 1), (-limit, -limit), (limit - 1, limit - 1),
                 (-17, -3), (-1, 1), (0, 0), (1, -1)]
    if width == 8:
        intervals += [(2**32, 2**32 + 3), (-2**53 - 1, -2**53), (2**53, 2**53 + 1)]
    for low, high in intervals:
        for value in sorted({low - 1, low, high, high + 1, 0}):
            if -limit <= value < limit:
                yield low, high, value


def ranges(model, width, mode, *, guard=1234, trap=1, flip_bit=False):
    """RTT must leave the original integer directly over the guard or descriptor."""
    word, pointer = MODELS[model]
    data = [f"caught\n con 0\nwidth\n con {width}\n"]
    body = [" loc 2\n sim\n"] if mode == "masked" else []
    oracle = []
    caught = 0
    for i, (low, high, value) in enumerate(vectors(width)):
        outside = not low <= value <= high
        data.append(f"d{i}\n rom {low}I{width},{high}I{width}\nv{i}\n con {value}I{width}\n")
        expected = value ^ (1 << (width * 8 - 1)) if flip_bit else value
        data.append(raw(f"r{i}", expected, width))
        oracle.append(dict(low=str(low), high=str(high), value=str(value), outside=outside,
                           bytesHex=value.to_bytes(width, "little", signed=True).hex()))
        for dynamic in (False, True):
            if outside and mode == "checked":
                body.append(f" lpi $handler\n sig\n asp {pointer}\n")
                caught += 1
            body.append(" loc 1234\n")
            if dynamic:
                # A copy of both bounds lies below the operand on the stack.
                body.append(f" lae d{i}\n loi {2 * width}\n")
            body.append(f" lae v{i}\n loi {width}\n")
            if dynamic:
                body.append(f" lor 1\n adp {width}\n loe width\n rck\n")
            else:
                body.append(f" lae d{i}\n rck {width}\n")
            body.append(f" lae r{i}\n loi {width}\n cms {width}\n zne *1\n")
            if dynamic:
                body.append(f" lae d{i}\n loi {2 * width}\n cms {2 * width}\n zne *1\n")
            body.append(f" loc {guard}\n cmi {word}\n zne *1\n loe caught\n loc {caught}\n bne *1\n")
    handler = (f" pro $handler,0\n lol 0\n loc {trap}\n bne *2\n ine caught\n rtt\n"
               "2\n loc 42\n loc 1\n mon\n end 0\n")
    return prefix(model) + "".join(data) + finish("".join(body), handler), oracle


def fixtures(model, fixture, report):
    word, _ = MODELS[model]
    for width in ((2, 4, 8) if word == 2 else (4, 8)):
        for mode in ("checked", "masked", "unchecked"):
            source, oracle = ranges(model, width, mode)
            label = f"rck-{width}-{mode}"
            report["oracles"][f"{model}-{label}"] = oracle
            fixture(model, label, source, checked=mode != "unchecked", before=width == 8)

    for label, change, status in (("wrong-high-bit", dict(flip_bit=True), 41),
                                  ("wrong-stack", dict(guard=1235), 41),
                                  ("wrong-trap", dict(trap=3), 42)):
        source, _ = ranges(model, 8, "checked", **change)
        fixture(model, label, source, status)

    data = prefix(model) + "bounds\n rom -1I8,1I8\n" + raw("value", 2**53 + 1)
    load = " lae value\n loi 8\n"
    check = " lae bounds\n rck 8\n"
    overflow = " loc 3\n trp\n"
    fixture(model, "range-first", data + finish(load + check + overflow), 1, "Range bound error")
    fixture(model, "overflow-first", data + finish(overflow + load + check), 1, "Integer overflow")
    fixture(model, "restore-mask", data + finish(
        load + " loc 2\n sim\n" + check + " loc 0\n sim\n" + check), 1, "Range bound error")

    # HP is the exclusive end of data. A partial descriptor must fail before
    # either comparison, but masked and unchecked RCK must not read it.
    partial = " lor 2\n adp -8\n rck 8\n"
    fixture(model, "short-bounds", data + finish(load + partial), 1, "Addressing non existent memory")
    for mode in ("masked", "unchecked"):
        mask = " loc 2\n sim\n" if mode == "masked" else ""
        fixture(model, f"short-{mode}", data + finish(
            mask + load + partial + load + " cms 8\n zne *1\n"), checked=mode != "unchecked")
    for width in (0, 1, 6, 16, -1) + ((2,) if word == 4 else ()):
        fixture(model, f"invalid-width-{width}", data + f"width\n con {width}\n" + finish(
            load + " lor 2\n loe width\n rck\n"), 1, ODD)
    fixture(model, "invalid-immediate", data + finish(
        " loc 2\n sim\n" + load + " lor 2\n rck 16\n"), 1, ODD, checked=False)

    marker = " cal $marker\n"
    helper = f" pro $marker,0\n loc 7\n ret {word}\n end 0\n"
    for after in (False, True):
        body = " zer 8\n lae bounds\n" + (" rck 8\n" + marker if after else marker + " rck 8\n")
        fixture(model, "fra-after" if after else "fra-before", data + finish(
            body + f" lfr {word}\n asp {8 + word}\n", helper), fra=not after)


if __name__ == "__main__":
    raise SystemExit(qualify("rck", __doc__, fixtures))
