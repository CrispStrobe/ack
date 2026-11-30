from build.ab import targetof, filenameof, filenamesof
from build.toolchain import Toolchain
from build.c import cfile, clibrary, cprogram
from build.utils import collectattrs
import os
from os.path import *


class AckToolchain(Toolchain):
    PREFIX = "ACK"
    CC = [
        "ACKDIR=$(INSDIR) $(INSDIR)/bin/ack $(ACKCFLAGS) $[cflags] -m$[plat] -c -o $[outs[0]] $[ins]"
    ]
    CLINK = [
        "ACKDIR=$(INSDIR) $(INSDIR)/bin/ack -m$[plat] -.$[lang] -o $[outs[0]] $[ins] $(ACKLDFLAGS) $[ldflags]"
    ]
    AR = ["$(INSDIR)/bin/aal qc $[outs] $[ins]"]
    if os.name == "nt":
        # Keep each native invocation below the Windows process argument limit.
        AR = ["""archive="$[outs[0]]"
temporary="$archive.tmp"
rm -f "$temporary"
trap 'rm -f "$temporary"' 0
set --
for object in $[ins]; do
    set -- "$@" "$object"
    if [ "$#" -eq 64 ]; then
        $(INSDIR)/bin/aal qc "$temporary" "$@"
        set --
    fi
done
if [ "$#" -ne 0 ]; then
    $(INSDIR)/bin/aal qc "$temporary" "$@"
fi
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
EM_PLATS = {"em22"}


def ackclibrary(name, plat=None, **kwargs):
    assert plat
    if plat in EM_PLATS:
        kwargs["cflags"] = list(kwargs.get("cflags", [])) + ["-O", "-LIB"]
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
