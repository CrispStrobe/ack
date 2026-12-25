from build.c import hostcprogram
from mach.strict import strict

hostcprogram(
    name="testrunner",
    srcs=["./testrunner.c"],
    deps=["modules/src/data"],
    cflags=strict("-Wno-unused-parameter"),
)
