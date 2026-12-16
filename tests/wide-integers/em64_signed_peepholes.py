"""Programs whose first checked instruction can disappear during peephole optimization."""


def peephole_cases(model, prefix, finish, raw):
    minimum = -(1 << 63)
    maximum = (1 << 63) - 1
    min_load = " lae minimum\n loi 8\n"
    lhs_load = " lae left\n loi 8\n"
    overflow = "Integer overflow"

    # Negating MIN traps before the next operation, even when a replacement
    # such as (-1 - MIN) or (0 + MIN) would itself be representable.
    for following, left in (("ngi", None), ("adi", -1), ("sbi", 0)):
        source = prefix(model) + raw("minimum", minimum)
        body = min_load
        if left is not None:
            source += raw("left", left)
            body = lhs_load + body
        yield ("neg-then-" + following, source + finish(
            body + f" ngi 8\n {following} 8\n asp 8\n"), 1, overflow)

    # Moving NGI to the other side changes which instruction traps first.
    # MIN / -1 overflows before NGI. Negating the divisor first instead
    # would produce MIN / 1 and incorrectly erase the original overflow.
    for operation, left, right in (("mli", 17, minimum), ("dvi", minimum, -1)):
        source = prefix(model) + raw("left", left) + raw("right", right)
        body = lhs_load + " lae right\n loi 8\n" + f" {operation} 8\n ngi 8\n asp 8\n"
        yield operation + "-then-neg", source + finish(body), 1, overflow

    if model != "em44":
        return

    # In EM44 a two-word immediate LDC is illegal. Both optimizers used to
    # collapse the chain to zero and then erase the LDC, concealing that trap.
    for first in ("adi", "sbi"):
        for second in ("adi", "sbi"):
            second_constant = -1 if first == second else 1
            body = lhs_load + f" ldc 1\n {first} 8\n ldc {second_constant}\n {second} 8\n asp 8\n"
            yield (f"ldc-{first}-{second}", prefix(model) + raw("left", maximum) + finish(body),
                   1, "Illegal instruction")

    # A word local may contain the high half of an eight-byte operand.
    # Replacing the full addition/subtraction with INL/DEL changes its operand.
    for operation in ("adi", "sbi"):
        for unit in (1, -1):
            high_word = 0 if unit == 1 else -1
            left = maximum if (operation == "adi") == (unit == 1) else minimum
            helper = (" pro $compute,4\n" + f" loc {high_word}\n stl -4\n" + lhs_load +
                      f" lol -4\n loc {unit}\n {operation} 8\n stl -4\n asp 4\n"
                      " ret 0\n end 4\n")
            yield (f"local-{operation}-{unit}", prefix(model) + raw("left", left) +
                   finish(" cal $compute\n", helper), 1, overflow)
