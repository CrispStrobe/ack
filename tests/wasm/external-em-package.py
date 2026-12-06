#!/usr/bin/env python3
"""Check the complete physical and decoded inventory of an external-EM ZIP."""

import base64
from hashlib import sha256
import json
from pathlib import Path
import sys
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parents[2]
TARGETS = {"em22", "em44", "cpm", "pc86", "msdos86", "linux386"}
RUNTIME_MODULES = {"ack", "runtime", "worker", "em", "em-runtime", "em-worker",
                   "cpm", "cpm-runtime", "cpm-worker"}
NOTICES = {"ACK-Copyright.txt", "Joypace-NOTICE.txt", "8080-NOTICE.txt",
           "Emscripten-LICENSE.txt", "musl-COPYRIGHT.txt", "compiler-rt-LICENSE.txt",
           "libcxxabi-LICENSE.txt", "libunwind-LICENSE.txt"}


def check_inventory(rows, contents):
    assert len(rows) == len(contents), "inventory count differs from actual files"
    assert {row["path"] for row in rows} == contents.keys(), "inventory paths differ"
    for row in rows:
        data = contents[row["path"]]
        assert len(data) == row["bytes"] and sha256(data).hexdigest() == row["sha256"], row["path"]


def check(archive):
    with ZipFile(archive) as package:
        names = package.namelist()
        assert len(set(names)) == len(names), "duplicate ZIP entry"
        manifest = json.loads(package.read("manifest.json"))
        caps = manifest["capabilities"]
        assert caps["profile"] == "external-em" and caps["languages"] == ["em"]
        assert set(caps["targets"]) == TARGETS
        assert set(caps["externalEm"]["targets"]) == TARGETS
        assert all(detail["languages"] == ["em"] for detail in caps["targetDetails"].values())
        for target, detail in caps["targetDetails"].items():
            assert "pascalConsoleProfile" not in detail, f"{target} advertises the Pascal frontend"
            assert "pascalCProviderVersion" not in detail, f"{target} advertises the Pascal C provider"

        # Independent expectations for the programs named by the six descriptors.
        programs = {"/ack/bin/aslod", "/ack/bin/aelflod"}
        programs.update("/ack/lib/ack/" + name for name in
                        ("em_encode", "em_int", "em_opt", "em_led", "em_ass", "cpm/top"))
        for target in ("linux386", "msdos86", "pc86", "cpm"):
            programs.update("/ack/lib/ack/" + target + "/" + name for name in ("as", "ncg"))
        assert manifest["stages"].keys() == programs, "unexpected or missing stage"
        expected = NOTICES | {"manifest.json", "filesystem.json", "ack-driver.mjs",
                              "ack-driver.wasm", "cpmemu.mjs", "cpmemu.wasm"}
        expected.update(name + ".mjs" for name in RUNTIME_MODULES)
        for stage in manifest["stages"].values():
            expected.update((stage["module"], stage["wasm"]))
        assert set(names) == expected, sorted(set(names) ^ expected)
        check_inventory(manifest["files"], {name: package.read(name) for name in names
                                            if name != "manifest.json"})

        source = (ROOT / "lang/cem/libcc.ansi/core/misc/termcap.c").read_bytes()
        assert package.read("Joypace-NOTICE.txt") == source.split(b"*/", 1)[0] + b"*/\n"
        fs = json.loads(package.read("filesystem.json"))
        contents = {entry["path"]: base64.b64decode(entry["data"], validate=True)
                    for entry in fs["files"]}
        assert len(contents) == len(fs["files"]) == manifest["filesystemFileCount"]
        expected_fs = {"/ack/share/ack/descr/" + name for name in TARGETS | {"fe"}}
        for target in TARGETS:
            startup = {"c-ansi.m"} if target in {"em22", "em44"} else {"c-ansi.o", "boot.o", "libem.a"}
            expected_fs.update("/ack/share/ack/" + target + "/" + name
                               for name in startup | {"libc.a", "libsys.a", "libend.a"})
        assert contents.keys() == expected_fs, sorted(contents.keys() ^ expected_fs)
        check_inventory(manifest["filesystemInventory"], contents)
        assert all(b"tgetent" in contents["/ack/share/ack/" + target + "/libc.a"]
                   for target in ("em22", "em44")), "termcap object disappeared; revisit its notice"
        print(f"Verified {len(names)} archive files, {len(contents)} runtime files, "
              f"{len(programs)} virtual stage paths and {len(TARGETS)} external-EM targets.")


if __name__ == "__main__":
    check(Path(sys.argv[1]))
