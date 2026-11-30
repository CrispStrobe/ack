from build import PLATS, A68_PLATS
from build.ab import export, simplerule, filenamesof
from build.ack import ackclibrary
from glob import glob
from os.path import dirname, basename, splitext
from lang.a68s.runtime import pascal_sources, source_groups

frontend = simplerule(
    name="frontend",
    ins=["./bootstrap.py", "util/int+int", "modules/src/em_data+em_data_hdr"],
    outs=["=a68s44", "=init5.image", "=cpem-em44", "=tailor", "=qualification.json"],
    deps=(glob("lang/a68s/aem/*") + glob("h/*.h") + glob("lang/pc/include/*.h")
          + ["./cpem/cpem.p", "./cpem/pc_size.h",
           "./util/tailor.p", "./liba68s/ini.c", "plat/em44+bootstrap", "+common"]),
    commands=["$(PYTHON) $[ins[0]] --build-only --host em44 --ackdir $(INSDIR) "
              "--runner $[ins[1]] --em-headers $[dirname(filenamesof([ins[2]])[0])] "
              "--workdir $[dir]"],
)

frontend_files = filenamesof([frontend])
export(name="all", items={
    "$(PLATDEP)/em_a68s44.out": frontend_files[0],
    "$(PLATDEP)/em_a68s_init44": frontend_files[1],
    "$(PLATIND)/doc/a68s/README.md": "./README.md",
}, deps=["util/int+a68s44"])

for endian in ("little", "big"):
    simplerule(
        name="runtime_" + endian,
        ins=["./runtime.py", ".+frontend", "util/int+int"],
        outs=["=" + splitext(name)[0] + ".e" for name in pascal_sources()] + ["=globale.e"],
        deps=glob("lang/a68s/liba68s/*") + ["+common"],
        commands=["$(PYTHON) $[ins[0]] --ackdir $(INSDIR) "
                  "--frontend $[dirname(filenamesof([ins[1]])[0])] --runner $[ins[2]] "
                  "--endian " + endian + " --workdir $[dir]"],
    )

groups = source_groups()
for plat in sorted(set(PLATS) & A68_PLATS):
    endian = "big" if plat in ("linux68k", "linuxppc", "osxppc", "qemuppc") else "little"
    ackclibrary(name="lib_" + plat, plat=plat,
        srcs=[".+runtime_" + endian, "./liba68s/ini.c", "./liba68s/e.h"]
              + ["./liba68s/" + name for name in groups["CFILES"]]
              + ["./liba68s/" + name for name in groups["EFILES"] if name != "globale.e"],
        deps=["lang/pc/include", "h", f"lang/cem/libcc.ansi+lib_{plat}"],
        cflags=["-P", "-Ilang/a68s/liba68s"])
    export(name="all_" + plat,
           items={"$(PLATIND)/" + plat + "/liba68s.a": ".+lib_" + plat},
           deps=[".+all"])
