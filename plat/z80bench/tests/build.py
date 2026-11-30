from tests.plat.build import plat_testsuite

plat_testsuite(
    name="tests",
    plat="z80bench",
    method="plat/z80bench/emu",
    # The "basic" set is left out: tests/plat/basic/data links to a 39100-byte
    # image, larger than the 32 KB ROM. plat/z80bench/tests/parity covers an
    # integer ACK BASIC program instead.
    sets=["core", "bugs", "m2"],
)
