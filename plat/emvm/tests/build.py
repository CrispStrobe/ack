from tests.plat.build import plat_testsuite

plat_testsuite(
    name="tests",
    plat="emvm",
    method="util/emvm",
    sets=["core", "bugs", "m2"],
    # em_ass rejects this hand-written EM source ("no pseudo after data
    # label"); it fails to assemble with or without the em_ass rescan.
    skip=["tests/plat/core/cii,e,.e"],
)
