#!/usr/bin/env python3
"""Check the installed Linux SDK probe with small dynamic and static tools."""

import json
import copy
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import tempfile
import unittest

import linux_runtime


DRIVER = "bin/ack"
HELPER = "lib/ack/ego/ic"
PRIVATE = "liback-runtime-fixture.so.987"
CHECKER = "bin/ack-check-runtime"


class ReleaseBaselineTests(unittest.TestCase):
    def setUp(self):
        # Dependencies observed in the qualified Ubuntu 24.04 SDK. The failed
        # ubuntu-latest rehearsal raised both requirements on identical source.
        self.runtime = {"highestGlibcSymbol": "GLIBC_2.34",
                        "libraries": {"libc.so.6": [DRIVER, HELPER],
                                      "libconfig.so.9": [HELPER]}}

    def test_qualified_and_older_glibc_requirements(self):
        for version in ("GLIBC_2.34", "GLIBC_2.17", "GLIBC_2.9"):
            with self.subTest(version=version):
                self.runtime["highestGlibcSymbol"] = version
                linux_runtime.check_release_baseline(self.runtime)

    def test_rehearsal_dependency_drift(self):
        # Either dependency change alone must block publication too.
        for glibc, soname in (("GLIBC_2.42", "libconfig.so.9"),
                              ("GLIBC_2.34", "libconfig.so.11"),
                              ("GLIBC_2.42", "libconfig.so.11")):
            with self.subTest(glibc=glibc, soname=soname):
                runtime = copy.deepcopy(self.runtime)
                runtime["highestGlibcSymbol"] = glibc
                runtime["libraries"] = {"libc.so.6": [DRIVER, HELPER], soname: [HELPER]}
                with self.assertRaisesRegex(ValueError, "Linux release runtime baseline exceeded") as caught:
                    linux_runtime.check_release_baseline(runtime)
                if glibc == "GLIBC_2.42":
                    self.assertIn(glibc, str(caught.exception))
                if soname == "libconfig.so.11":
                    self.assertIn(soname, str(caught.exception))

    def test_static_tools_need_no_runtime(self):
        linux_runtime.check_release_baseline({"highestGlibcSymbol": None, "libraries": {}})

    def test_unresolved_glibc_requirement(self):
        for version in (None, "GLIBC_PRIVATE", "2.34"):
            with self.subTest(version=version):
                self.runtime["highestGlibcSymbol"] = version
                with self.assertRaisesRegex(ValueError, "glibc symbol version"):
                    linux_runtime.check_release_baseline(self.runtime)


def compile_c(output, source, *options):
    output.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["cc", "-x", "c", "-", *options, "-o", output],
                   input=source, text=True, check=True, timeout=30)


@unittest.skipUnless(platform.system() == "Linux" and platform.machine() == "x86_64",
                     "requires a Linux x86-64 host")
class LinuxRuntimeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        work = Path(temp.name)
        cls.sdk = work / "source"
        cls.libs = work / "private libraries"
        cls.libs.mkdir()

        compile_c(cls.libs / PRIVATE, "int probe(void) { return 1; }",
                  "-fPIC", "-shared", "-Wl,-soname," + PRIVATE)
        # The loader must resolve both tools without entering either main.
        marker = """
            #include <stdio.h>
            #include <stdlib.h>
            static void mark(void) {
                const char *name = getenv("ACK_TEST_MARKER");
                FILE *marker = name ? fopen(name, "w") : NULL;
                if (marker) fclose(marker);
            }
        """
        compile_c(cls.sdk / DRIVER, marker + """
            #include <sys/epoll.h>
            int main(void) { mark(); return epoll_create1(0); }
        """)
        compile_c(cls.sdk / HELPER, marker + """
            #include <time.h>
            extern int probe(void);
            int main(void) {
                struct timespec t;
                mark();
                return probe() + clock_gettime(CLOCK_MONOTONIC, &t);
            }
        """, "-L" + str(cls.libs), "-l:" + PRIVATE)
        target = cls.sdk / "share/ack/examples/target"
        target.parent.mkdir(parents=True)
        shutil.copy2(cls.sdk / HELPER, target)
        checker = cls.sdk / CHECKER
        shutil.copyfile(linux_runtime.__file__, checker)
        checker.chmod(0o755)

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.work = Path(temp.name)
        self.root = shutil.copytree(self.sdk, self.work / "relocated sdk")

    def record(self):
        metadata = {"host": "linux-x86_64", "linuxRuntime": linux_runtime.inventory(self.root)}
        (self.root / "SOURCE.json").write_text(json.dumps(metadata), encoding="utf-8")
        return metadata["linuxRuntime"]

    def check_runtime(self, with_library=True):
        marker = self.work / "ran-tool"
        env = dict(os.environ, ACK_TEST_MARKER=str(marker), LC_ALL="C")
        env.pop("LD_LIBRARY_PATH", None)
        if with_library:
            env["LD_LIBRARY_PATH"] = str(self.libs)
        result = subprocess.run([self.root / CHECKER], cwd=self.work, env=env, timeout=20,
                                text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        self.assertFalse(marker.exists(), "the runtime check executed a tool")
        return result

    def test_host_inventory_after_relocation(self):
        info = linux_runtime.inventory(self.root)
        self.assertEqual(info["tools"], [DRIVER, HELPER])
        self.assertEqual(info["libraries"]["libc.so.6"], [DRIVER, HELPER])
        self.assertEqual(info["libraries"][PRIVATE], [HELPER])
        self.assertEqual(info, linux_runtime.inventory(self.sdk))

    def test_numeric_glibc_order(self):
        # epoll_create1 needs 2.9, clock_gettime needs 2.17 and the startup
        # objects can require a newer version, depending on the build host.
        output = subprocess.check_output(["readelf", "--version-info", DRIVER, HELPER],
                                         cwd=self.root, text=True, timeout=10)
        versions = set(re.findall(r"GLIBC_[0-9.]+", output))
        self.assertIn("GLIBC_2.9", versions)
        highest = max(versions, key=lambda v: tuple(map(int, v[6:].split("."))))
        self.assertNotEqual(highest, max(versions))
        self.assertEqual(linux_runtime.inventory(self.root)["highestGlibcSymbol"], highest)

    def test_missing_library_in_nested_tool(self):
        self.record()
        missing = self.check_runtime(with_library=False)
        self.assertNotEqual(missing.returncode, 0, missing.stdout)
        self.assertIn(PRIVATE, missing.stdout)
        self.assertIn(HELPER, missing.stdout)
        available = self.check_runtime()
        self.assertEqual(available.returncode, 0, available.stdout)

    def test_resolved_library_path_contains_not_found(self):
        self.record()
        self.libs = shutil.copytree(self.libs, self.work / "not found in default path")
        result = self.check_runtime()
        self.assertEqual(result.returncode, 0, result.stdout)

    def test_mixed_then_fully_static_tools(self):
        # A freestanding entry point needs no static libc installation.
        compile_c(self.root / DRIVER, "void _start(void) { __builtin_trap(); }",
                  "-static", "-nostdlib")
        mixed = self.record()
        self.assertEqual(mixed["staticTools"], [DRIVER])
        self.assertEqual(mixed["libraries"]["libc.so.6"], [HELPER])
        missing = self.check_runtime(with_library=False)
        self.assertNotEqual(missing.returncode, 0, missing.stdout)
        self.assertIn(PRIVATE, missing.stdout)

        shutil.copy2(self.root / DRIVER, self.root / HELPER)
        static = self.record()
        self.assertEqual(static["staticTools"], [DRIVER, HELPER])
        self.assertEqual(static["libraries"], {})
        self.assertIsNone(static["interpreter"])
        self.assertIsNone(static["highestGlibcSymbol"])
        result = self.check_runtime(with_library=False)
        self.assertEqual(result.returncode, 0, result.stdout)

    def test_static_metadata_cannot_skip_changed_tool(self):
        compile_c(self.root / HELPER, "void _start(void) { __builtin_trap(); }",
                  "-static", "-nostdlib")
        info = self.record()
        self.assertEqual(info["staticTools"], [HELPER])
        # A partial SDK update can leave the old static classification behind.
        # The replacement has the same path and ELF machine, but needs a library.
        shutil.copy2(self.sdk / HELPER, self.root / HELPER)
        result = self.check_runtime(with_library=False)
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertIn(HELPER, result.stdout)

        self.record()
        missing = self.check_runtime(with_library=False)
        self.assertNotEqual(missing.returncode, 0, missing.stdout)
        self.assertIn(PRIVATE, missing.stdout)
        available = self.check_runtime()
        self.assertEqual(available.returncode, 0, available.stdout)

    def test_missing_tool(self):
        self.record()
        (self.root / HELPER).unlink()
        result = self.check_runtime()
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertIn(HELPER, result.stdout)

    def test_missing_execute_permission(self):
        self.record()
        (self.root / HELPER).chmod(0o644)
        with self.assertRaises(ValueError):
            linux_runtime.inventory(self.root)
        result = self.check_runtime()
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertIn(HELPER, result.stdout)

    def test_current_user_cannot_execute_tool(self):
        if os.geteuid() == 0:
            self.skipTest("root can execute a file with any execute bit set")
        self.record()
        helper = self.root / HELPER
        # The group has execute permission, but the owning user does not.
        helper.chmod(0o654)
        self.assertFalse(os.access(helper, os.X_OK))
        with self.assertRaises(PermissionError):
            subprocess.run([helper], capture_output=True, timeout=10)
        result = self.check_runtime()
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertIn(HELPER, result.stdout)

    def test_wrong_elf_machine(self):
        with (self.root / HELPER).open("r+b") as stream:
            stream.seek(18)  # ELF64 e_machine
            stream.write((183).to_bytes(2, "little"))  # EM_AARCH64
        with self.assertRaises(ValueError):
            linux_runtime.inventory(self.root)


if __name__ == "__main__":
    unittest.main()
