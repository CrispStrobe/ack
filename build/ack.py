from build.ab import targetof, filenameof, filenamesof
from build.toolchain import Toolchain
from build.c import cfile, clibrary, cprogram
from build.utils import collectattrs
from os.path import *


class AckToolchain(Toolchain):
    PREFIX = "ACK"
    CC = [
        "ACKDIR=$(INSDIR) $(INSDIR)/bin/ack $(ACKCFLAGS) $[cflags] -m$[plat] -c -o $[outs[0]] $[ins]"
    ]
    CLINK = [
        "ACKDIR=$(INSDIR) $(INSDIR)/bin/ack -m$[plat] -.$[lang] -o $[outs[0]] $[ins] $(ACKLDFLAGS) $[ldflags]"
    ]
    # printf is a shell builtin: the member list can exceed the native process
    # argument limit without invoking aal with that argument list. Keep one
    # archiver invocation so duplicate/truncated member names retain their
    # original ordering and index semantics. Build a fresh temporary archive,
    # then replace the complete output only after the archiver succeeds.
    AR = ["""archive="$[outs[0]]"
temporary="$archive.tmp"
members="$temporary.members"
trap 'rm -f "$temporary" "$members"' 0
printf '%s\\n' $[ins] > "$members"
rm -f "$temporary"
$(INSDIR)/bin/aal qcF "$temporary" "$members"
mv -f "$temporary" "$archive"
"""]

    def is_source_file(f):
        return (
            f.endswith(".c")
            or f.endswith(".S")
            or f.endswith(".s")
            or f.endswith(".e")
            or f.endswith(".mod")
            or f.endswith(".bas")
            or f.endswith(".p")
        )


def ackcfile(name, plat=None, **kwargs):
    assert plat
    kwargs["deps"] = kwargs.get("deps", []) + [
        f"plat/{plat}+tools",
        f"plat/{plat}/include",
        "+common",
    ]
    kwargs["args"] = kwargs.get("args", {}) | {"plat": plat}
    return cfile(name=name, toolchain=AckToolchain, **kwargs)


# Plats whose output is EM code linked by em_ass. em_ass loads an archive
# member selectively only if it carries a library message, which em_opt adds
# under -LIB (and em_opt runs only under -O). Without it, every member of
# every library is linked into every program.
EM_PLATS = {"em22", "emvm", "em24", "em44"}
I51_PLATS = {"stc12", "stc15", "stc89", "stc15w", "mcs51"}


def ackclibrary(name, plat=None, **kwargs):
    assert plat
    if plat in EM_PLATS:
        kwargs["cflags"] = list(kwargs.get("cflags", [])) + ["-O", "-LIB"]
    elif plat in I51_PLATS:
        # the i51 back end leaves out the SFR window checks in -LIB code
        kwargs["cflags"] = list(kwargs.get("cflags", [])) + ["-LIB"]
    elif plat == "linuxarm":
        # so that programs with and without this option can use the libraries
        kwargs["cflags"] = list(kwargs.get("cflags", [])) + ["-fregister-arguments"]
    kwargs["deps"] = kwargs.get("deps", []) + [
        f"plat/{plat}+tools",
        f"plat/{plat}/include",
        "+common",
    ]
    kwargs["args"] = kwargs.get("args", {}) | {"plat": plat}
    return clibrary(name=name, toolchain=AckToolchain, **kwargs)


def ackcprogram(name, lang, plat=None, **kwargs):
    assert plat
    kwargs["deps"] = kwargs.get("deps", []) + [
        f"plat/{plat}+all",
        "+common",
    ]
    kwargs["args"] = kwargs.get("args", {}) | {"plat": plat, "lang": lang}
    return cprogram(name=name, toolchain=AckToolchain, **kwargs)


def _combine(list1, list2):
    r = list(list1)
    for i in list2:
        if i not in r:
            r.append(i)
    return r


def _indirect(deps, name):
    r = []
    for d in deps:
        r = _combine(r, d.args.get(name, [d]))
    return r


def exportheaders(lib, prefix=""):
    lib = targetof(lib)
    hdrdeps = collectattrs(targets=[lib], name="cheader_deps")
    hh = {}
    for h in collectattrs(targets=hdrdeps, name="cheader_files"):
        for f in filenamesof([h]):
            r = relpath(f, h.dir)
            hh[join(prefix, r)] = f
    return hh
