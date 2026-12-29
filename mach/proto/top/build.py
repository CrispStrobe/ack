from build.ab import Rule, Targets, filenamesof
from build.c import clibrary, cprogram
from mach.strict import strict
from util.topgen.build import topgen


@Rule
def build_top(self, name, arch, srcs: Targets = None, extra_cflags=None):
    t = topgen(name=f"{self.localname}_topgen", src=f"mach/{arch}/top/table")

    extra_srcs = list(srcs or [])
    extra_deps = []
    if extra_srcs and extra_cflags:
        extra_lib = clibrary(
            name=f"{self.localname}_extra",
            cflags=list(extra_cflags),
            srcs=extra_srcs,
        )
        # the table includes headers of the machine
        extra_srcs = [f for f in filenamesof(extra_srcs) if f.endswith(".h")]
        extra_deps = [extra_lib]

    cprogram(
        replaces=self,
        cflags=[f"-Imach/{arch}/top"] + strict("-Wno-unused-parameter"),
        deps=["modules/src/data"] + extra_deps,
        srcs=[
            "mach/proto/top/queue.c",
            "mach/proto/top/queue.h",
            "mach/proto/top/top.c",
            "mach/proto/top/top.h",
            t,
        ]
        + extra_srcs,
    )
