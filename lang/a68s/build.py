from build import PLATS, A68_PLATS, A68_MODELS, A68_MODEL_PLATS
from build.ab import export, simplerule, filenamesof
from build.ack import ackclibrary
from build.c import cfile
from glob import glob
from os.path import dirname, splitext
from lang.a68s.runtime import pascal_sources, source_groups


def runtime_file(**kwargs):
    # Readable EM is whitespace-sensitive: CPP source markers can remove the
    # leading space of an instruction after an include. C keeps those markers
    # so its final source record names the logical file, not a temporary .i.
    if filenamesof(kwargs["srcs"])[0].endswith(".e"):
        kwargs["cflags"] = [*kwargs["cflags"], "-P"]
    return cfile(**kwargs)


frontends = {}
exports = {"$(PLATIND)/doc/a68s/README.md": "./README.md"}
for model in sorted(A68_MODELS):
    # Keep the existing 4/4 rule and output names stable.
    suffix = "" if model == "44" else model
    frontend = simplerule(
        name="frontend" + suffix,
        ins=["./bootstrap.py", "util/int+int", "modules/src/em_data+em_data_hdr"],
        outs=["=a68s" + model, "=init5.image", "=cpem-em" + model, "=tailor", "=qualification.json"],
        deps=(glob("lang/a68s/aem/*") + glob("h/*.h") + glob("lang/pc/include/*.h")
              + ["./models.py", "./cpem/cpem.p", "./cpem/pc_size.h", "./util/tailor.p",
                 "./liba68s/ini.c", "plat/em" + model + "+bootstrap", "+common"]),
        commands=["$(PYTHON) $[ins[0]] --build-only --model " + model + " --host em" + model
                  + " --ackdir $(INSDIR) --runner $[ins[1]] "
                  "--em-headers $[dirname(filenamesof([ins[2]])[0])] --workdir $[dir]"],
    )
    frontends[model] = frontend
    files = filenamesof([frontend])
    exports["$(PLATDEP)/em_a68s" + model + ".out"] = files[0]
    exports["$(PLATDEP)/em_a68s_init" + model] = files[1]
    for endian in ("little", "big"):
        simplerule(
            name="runtime" + suffix + "_" + endian,
            ins=["./runtime.py", frontend, "util/int+int"],
            outs=["=" + splitext(name)[0] + ".e" for name in pascal_sources()] + ["=globale.e"],
            deps=glob("lang/a68s/liba68s/*") + ["./models.py", "+common"],
            commands=["$(PYTHON) $[ins[0]] --ackdir $(INSDIR) --model " + model
                      + " --frontend $[dirname(filenamesof([ins[1]])[0])] --runner $[ins[2]] "
                      "--endian " + endian + " --workdir $[dir]"],
        )

export(name="all", items=exports, deps=["util/int+a68s" + model for model in sorted(A68_MODELS)])

groups = source_groups()
for plat in sorted(set(PLATS) & A68_PLATS):
    model = next(model for model, plats in A68_MODEL_PLATS.items() if plat in plats)
    suffix = "" if model == "44" else model
    endian = "big" if plat in ("linux68k", "linuxppc", "osxppc", "qemuppc", "minix68k") else "little"
    ackclibrary(name="lib_" + plat, plat=plat,
        srcs=[".+runtime" + suffix + "_" + endian, "./liba68s/ini.c", "./liba68s/e.h"]
              + ["./liba68s/" + name for name in groups["CFILES"]]
              + ["./liba68s/" + name for name in groups["EFILES"] if name != "globale.e"],
        deps=["lang/pc/include", "h", f"lang/cem/libcc.ansi+lib_{plat}"],
        cflags=["-Ilang/a68s/liba68s"], cfilerule=runtime_file)
    export(name="all_" + plat,
           items={"$(PLATIND)/" + plat + "/liba68s.a": ".+lib_" + plat},
           deps=[".+all"])
