#!/usr/bin/env python3
"""Independent corruption and deletion-scope controls for the EM rebuild gate."""

import importlib.util
import os
from pathlib import Path, PurePosixPath
import select
import signal
import subprocess
import sys
import tempfile
import tarfile
import unittest


ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location("em_rebuild", ROOT / "scripts/test-em-library-rebuild.py")
gate = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(gate)


class ArchiveControls(unittest.TestCase):
    # Hand-encoded two-member V7 archive: a.o is three bytes, b.o is two.
    first = b"a.o" + b"\0" * 11 + b"\0" * 8 + b"\0\0\x03\0" + b"ABC" + b"\0"
    second = b"b.o" + b"\0" * 11 + b"\0" * 8 + b"\0\0\x02\0" + b"DE"
    archive = b"\x2c\xff" + first + second
    contents = {"a.o": b"ABC", "b.o": b"DE"}

    def test_exact_input_members(self):
        self.assertEqual(gate.check_archive(self.archive, ["a.o", "b.o"], self.contents.__getitem__),
                         {"members": 2, "zeroPaddingBytes": 1})

    def test_metadata_does_not_change_payload_contract(self):
        altered = bytearray(self.archive)
        altered[16:24] = bytes(range(8))
        self.assertEqual(gate.check_archive(altered, ["a.o", "b.o"], self.contents.__getitem__)["members"], 2)

    def test_wrong_magic_name_size_data_padding_and_truncation_are_rejected(self):
        for label, offset in (("magic", 0), ("name", 2), ("length-high", 24),
                              ("length-low", 26), ("data", 28), ("padding", 31)):
            with self.subTest(label=label):
                data = bytearray(self.archive)
                data[offset] ^= 1
                with self.assertRaises(RuntimeError):
                    gate.check_archive(data, ["a.o", "b.o"], self.contents.__getitem__)
        for data in (self.archive[:-1], self.archive + b"\0", b"\x2c\xff" + self.first[:-1]):
            with self.subTest(length=len(data)), self.assertRaises(RuntimeError):
                gate.check_archive(data, ["a.o", "b.o"], self.contents.__getitem__)

    def test_changed_input_or_order_cannot_be_hidden_by_normalization(self):
        wrong_input = {"a.o": b"AXC", "b.o": b"DE"}
        with self.assertRaises(RuntimeError):
            gate.check_archive(self.archive, ["a.o", "b.o"], wrong_input.__getitem__)
        with self.assertRaises(RuntimeError):
            gate.check_archive(self.archive, ["b.o", "a.o"], self.contents.__getitem__)


class RebuildControls(unittest.TestCase):
    def test_preflight_distinguishes_killed_timed_out_and_pending_work(self):
        gate.check_preflight_result({"exitCode": 0, "timedOut": False}, "ninja: no work to do.\n")
        for probe, text, message in (({"exitCode": -9, "timedOut": False}, "", "SIGKILL"),
                                      ({"exitCode": -15, "timedOut": True}, "", "timed out"),
                                      ({"exitCode": 1, "timedOut": False}, "bad graph", "process failed"),
                                      ({"exitCode": 0, "timedOut": False}, "[1/1] sh recipe", "pending work")):
            with self.subTest(message=message), self.assertRaisesRegex(RuntimeError, message):
                gate.check_preflight_result(probe, text)

    def test_manifest_target_scope_must_bind_the_complete_graph(self):
        native = PurePosixPath(".obj/native")
        rows = [{"path": f"/ack/share/ack/{platform}/libc.a"} for platform in gate.PLATFORMS]
        manifest = {"filesystemInventory": rows}
        targets = gate.manifest_archive_targets(manifest, native)
        plan = {"archives": [{"staged": f".obj/native/staging/share/ack/{platform}/libc.a"}
                             for platform in gate.PLATFORMS]}
        gate.check_preflight_targets(targets, plan)
        for changed in (targets[:-1], targets + [targets[0]]):
            with self.subTest(targets=changed), self.assertRaisesRegex(RuntimeError, "validated rebuild scope"):
                gate.check_preflight_targets(changed, plan)
        for bad_rows in (rows[:-1], rows + [rows[0]],
                         rows + [{"path": "/ack/share/ack/em22/unsafe$file.a"}]):
            with self.subTest(rows=bad_rows), self.assertRaises(RuntimeError):
                gate.manifest_archive_targets({"filesystemInventory": bad_rows}, native)

    def test_preview_uses_recipe_keys_and_requires_each_exactly_once(self):
        recipes = {"one.sh": {"bytes": 12, "sha256": "a"}, "two.sh": {"bytes": 15, "sha256": "b"}}
        self.assertEqual(gate.check_scheduled_recipes("[1/2] sh one.sh\n[2/2] sh two.sh\n", recipes), 2)
        for text in ("[1/1] sh one.sh\n", "[1/3] sh one.sh\n[2/3] sh one.sh\n[3/3] sh two.sh\n",
                     "[1/2] sh one.sh\n[2/2] sh extra.sh\n", "ninja: no work to do.\n"):
            with self.subTest(text=text), self.assertRaises(RuntimeError):
                gate.check_scheduled_recipes(text, recipes)

    def test_executed_commands_require_real_recipes_despite_diagnostics(self):
        recipes = {"one.sh": {"bytes": 12, "sha256": "a"}}
        self.assertEqual(gate.check_scheduled_recipes("[1/1] sh one.sh\ncompiler diagnostic\n",
                                                     recipes, strict=False), 1)
        with self.assertRaises(RuntimeError):
            gate.check_scheduled_recipes("ninja: no work to do.\n", recipes, strict=False)

    def test_only_selected_staged_archive_hashes_may_change(self):
        before = {"files": [{"path": "bin/ack", "type": "file", "bytes": 7, "mode": 0o755, "sha256": "a"},
                            {"path": "share/ack/em24/libc.a", "type": "file", "bytes": 19,
                             "mode": 0o644, "sha256": "b"}]}
        after = {"files": [dict(row) for row in before["files"]]}
        after["files"][1]["sha256"] = "c"
        self.assertEqual(gate.retained_staging(before, after, {"share/ack/em24/libc.a"}),
                         ["share/ack/em24/libc.a"])
        after["files"][0]["sha256"] = "changed-host-tool"
        with self.assertRaisesRegex(RuntimeError, "retained staged file"):
            gate.retained_staging(before, after, {"share/ack/em24/libc.a"})
        after["files"][0]["sha256"] = "a"
        after["files"][1]["bytes"] += 1
        with self.assertRaisesRegex(RuntimeError, "size/type/mode"):
            gate.retained_staging(before, after, {"share/ack/em24/libc.a"})
        after["files"].pop()
        with self.assertRaisesRegex(RuntimeError, "membership"):
            gate.retained_staging(before, after, {"share/ack/em24/libc.a"})


@unittest.skipUnless(os.name == "posix", "process-group controls require POSIX")
class ProcessControls(unittest.TestCase):
    # The descendant announces readiness before its parent can exit. It writes
    # only when this test releases it *after* run_command returns, so this
    # checks surviving work without relying on a delayed-write timing race.
    descendant_program = """
import os, select, signal, sys, time
from pathlib import Path
root, mode = Path(sys.argv[1]), sys.argv[2]
(root / "leader.pid").write_text(str(os.getpid()))
read_end, write_end = os.pipe()
if os.fork() == 0:
    os.close(read_end)
    signal.signal(signal.SIGTERM, signal.SIG_IGN)
    incoming = os.open(root / "child-input", os.O_RDONLY)
    outgoing = os.open(root / "child-output", os.O_WRONLY)
    os.write(outgoing, b"R")
    (root / "child.pid").write_text(str(os.getpid()))
    os.write(write_end, b"R")
    os.close(write_end)
    if select.select([incoming], [], [], 10)[0] and os.read(incoming, 1) == b"W":
        (root / "late-output").write_text("descendant changed output after return")
        print("descendant changed log after return", flush=True)
        os.write(outgoing, b"W")
    os.close(incoming)
    os.close(outgoing)
    os._exit(0)
os.close(write_end)
if os.read(read_end, 1) != b"R":
    raise SystemExit("descendant did not become ready")
os.close(read_end)
if mode == "signal":
    os.kill(os.getpid(), signal.SIGKILL)
time.sleep(30)
"""

    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="ack-rebuild-process-")
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name).resolve()

    def run_descendant(self, mode):
        # Always stop our own group even when a baseline assertion fails. The
        # child also has a bounded input wait if the test is interrupted.
        os.mkfifo(self.root / "child-input")
        os.mkfifo(self.root / "child-output")
        outgoing = os.open(self.root / "child-input", os.O_RDWR | os.O_NONBLOCK)
        incoming = os.open(self.root / "child-output", os.O_RDONLY | os.O_NONBLOCK)
        descendant_closed = False
        try:
            logfile = self.root / "command.log"
            record = gate.run_command(
                [sys.executable, "-c", self.descendant_program, str(self.root), mode],
                self.root, dict(os.environ), logfile, 2)
            self.assertEqual(record["timedOut"], mode == "timeout")
            self.assertEqual(record["exitCode"], -signal.SIGTERM if mode == "timeout" else -signal.SIGKILL)
            self.assertEqual(os.read(incoming, 1), b"R")
            os.write(outgoing, b"W")
            self.assertEqual(select.select([incoming], [], [], 2)[0], [incoming])
            response = os.read(incoming, 1)
            self.assertEqual(response, b"", "descendant survived and accepted work after command returned")
            descendant_closed = True
            self.assertFalse((self.root / "late-output").exists())
            self.assertEqual(record["output"], gate.file_info(logfile))
        finally:
            leader = self.root / "leader.pid"
            # EOF proves the only descendant closed its writer. Avoid signalling
            # an already reaped or reused group after successful verification.
            if not descendant_closed and leader.exists():
                try:
                    os.killpg(int(leader.read_text()), signal.SIGKILL)
                except ProcessLookupError:
                    pass
            os.close(incoming)
            os.close(outgoing)

    def test_timeout_stops_descendant_after_parent_exits(self):
        self.run_descendant("timeout")

    def test_signal_terminated_parent_cannot_leave_descendant_writing(self):
        self.run_descendant("signal")

    def test_timeout_accepts_a_group_already_gone_after_graceful_exit(self):
        program = "import signal, sys, time; signal.signal(signal.SIGTERM, lambda *_: sys.exit(0)); time.sleep(30)"
        record = gate.run_command([sys.executable, "-c", program], self.root,
                                  dict(os.environ), self.root / "graceful.log", 2)
        self.assertTrue(record["timedOut"])
        self.assertEqual(record["exitCode"], 0)

    def test_normal_success_and_failure_preserve_status_and_output(self):
        for code in (0, 7):
            with self.subTest(exitCode=code):
                logfile = self.root / (str(code) + ".log")
                program = f"import sys; print('command output'); sys.exit({code})"
                record = gate.run_command([sys.executable, "-c", program], self.root,
                                          dict(os.environ), logfile, 5)
                self.assertFalse(record["timedOut"])
                self.assertEqual(record["exitCode"], code)
                self.assertEqual(logfile.read_bytes(), b"command output\n")
                self.assertEqual(record["output"], gate.file_info(logfile))


class ScopeControls(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="ack-rebuild-controls-")
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name).resolve()
        self.native = PurePosixPath(".obj/native")
        subprocess.run(["git", "init", "-q", str(self.root)], check=True)
        self.write("build/ab.ninja", "rule rule\n    command = $command\n")
        self.lines, self.payloads, self.objects, self.sources = ["include build/ab.ninja", ""], {}, {}, {}
        for platform in gate.PLATFORMS:
            staged = f".obj/native/staging/share/ack/{platform}/libc.a"
            raw = f".obj/native/lib/{platform}/library.a"
            member = f".obj/native/lib/{platform}/member.o"
            source = f"src/{platform}.c"
            export_script = f".obj/native/recipes/{platform}-export.sh"
            archive_script = f".obj/native/recipes/{platform}-archive.sh"
            member_script = f".obj/native/recipes/{platform}-member.sh"
            self.write(source, "int f(void) { return 7; }\n")
            self.write(member, "EM")
            self.write(raw, "archive fixture")
            self.write(staged, "archive fixture")
            self.write(export_script, f"( cp -H {raw} {staged} )\n")
            self.write(archive_script, f'( archive="{raw}"\n'
                       f'printf \'%s\\n\' {member} > "$members"\n'
                       '.obj/native/staging/bin/aal qcF "$temporary" "$members"\n)\n')
            self.write(member_script, "( ACKDIR=.obj/native/staging .obj/native/staging/bin/ack "
                       f"-O -LIB -m{platform} -c -o {member} {source} )\n")
            for output, dependencies, script in ((staged, raw, export_script),
                                                 (raw, member, archive_script),
                                                 (member, source, member_script)):
                self.lines += [f"build {output} :rule {dependencies}", f" command= sh {script}"]
            self.objects[platform], self.sources[platform] = member, source
            self.payloads[f"/ack/share/ack/{platform}/libc.a"] = b"not parsed by scope planner"
        self.graph = self.root / ".obj/native/build.ninja"
        self.graph.write_text("\n".join(self.lines) + "\n")

    def write(self, name, text):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        return path

    def plan(self):
        return gate.make_plan(self.root, self.native, self.payloads)

    def test_exact_generated_output_scope(self):
        plan = self.plan()
        self.assertEqual(len(plan["outputs"]), 12)
        self.assertEqual(len(plan["members"]), 4)
        self.assertEqual(len(plan["archives"]), 4)
        self.assertFalse(set(plan["outputs"]) & set(self.sources.values()))
        self.assertTrue(set(self.sources.values()) <= set(plan["protectedInputs"]))

    def test_projected_graph_keeps_exact_edges_and_commands_with_protected_leaves(self):
        # A retained generated source depends on an EM archive in the complete
        # graph. Rebuilding that archive must not regenerate this protected input.
        generator = ".obj/native/recipes/generate-source.sh"
        self.write(generator, "echo regeneration-is-outside-scope\n")
        with self.graph.open("a") as graph:
            graph.write("build src/em24.c :rule .obj/native/staging/share/ack/em22/libc.a\n"
                        + f" command= sh {generator}\n")
        plan = self.plan()
        destination = self.root / ".obj/rebuild.ninja"
        report = gate.write_selected_graph(self.root, plan, destination)
        original = gate.read_graph(self.graph, set(plan["outputs"]).__contains__)
        projected = gate.read_graph(destination, lambda name: True)
        self.assertEqual(original, projected)
        self.assertEqual(report["nodes"], 12)
        self.assertNotIn("src/em24.c", projected)
        self.assertNotIn(generator, destination.read_text())
        self.assertIn("src/em24.c", plan["protectedInputs"])
        self.assertIn("src/em24.c", projected[self.objects["em24"]]["dependencies"])

    def test_projection_refuses_changed_recipe_or_missing_output(self):
        plan = self.plan()
        data = self.graph.read_text()
        self.graph.write_text(data.replace("command= sh .obj/native/recipes/em22-member.sh",
                                           "command= sh .obj/native/recipes/em24-member.sh"))
        with self.assertRaisesRegex(RuntimeError, "projected recipe differs"):
            gate.write_selected_graph(self.root, plan, self.root / ".obj/changed.ninja")
        self.graph.write_text(data.replace("build " + self.objects["em22"], "build missing-member.o"))
        with self.assertRaisesRegex(RuntimeError, "omits an output"):
            gate.write_selected_graph(self.root, plan, self.root / ".obj/missing.ninja")

    def test_missing_package_archive_is_not_silently_omitted(self):
        del self.payloads["/ack/share/ack/em24/libc.a"]
        with self.assertRaisesRegex(RuntimeError, "do not agree"):
            self.plan()

    def test_unlisted_member_in_graph_is_rejected(self):
        data = self.graph.read_text().replace("library.a :rule .obj/native/lib/em22/member.o",
                                             "library.a :rule .obj/native/lib/em22/member.o unexpected.o")
        self.graph.write_text(data)
        with self.assertRaisesRegex(RuntimeError, "member disagreement"):
            self.plan()

    def test_wrong_compiler_destination_is_rejected(self):
        path = self.root / ".obj/native/recipes/em22-member.sh"
        path.write_text(path.read_text().replace("-o " + self.objects["em22"], "-o " + self.sources["em22"]))
        with self.assertRaisesRegex(RuntimeError, "compiler/output/platform"):
            self.plan()

    def test_tracked_generated_output_is_never_deleted(self):
        subprocess.run(["git", "add", "--", self.objects["em22"]], cwd=self.root, check=True)
        with self.assertRaisesRegex(RuntimeError, "tracked source"):
            self.plan()

    def test_file_and_parent_symlinks_are_rejected(self):
        member = self.root / self.objects["em22"]
        member.unlink()
        member.symlink_to(self.root / self.sources["em22"])
        with self.assertRaisesRegex(RuntimeError, "symlinked"):
            self.plan()
        member.unlink()
        directory = self.root / ".obj/native/link"
        directory.symlink_to(self.root / "src", target_is_directory=True)
        with self.assertRaisesRegex(RuntimeError, "symlinked"):
            gate.regular_file(self.root, ".obj/native/link/em22.c")

    def test_nonliteral_and_outside_outputs_are_rejected(self):
        for name in ("", ".", "../src/file.o", "a/../file.o", "/tmp/file.o", "a//b", "a/./b",
                     "$(touch x)", "a$file.o", "a\\file.o"):
            with self.subTest(name=name), self.assertRaises(RuntimeError):
                gate.safe_name(name)
        with self.assertRaisesRegex(RuntimeError, "outside"):
            gate.generated_file(self.root, self.native, self.sources["em22"], ".c")

    def test_failed_attempt_retains_surviving_changed_members(self):
        plan = self.plan()
        output = self.root / ".obj/evidence"
        output.mkdir()
        missing = plan["outputs"][0]
        (self.root / missing).unlink()
        changed = self.objects["em24"]
        (self.root / changed).write_bytes(b"new failing member bytes")
        report = {"status": "failed", "invalidationTargets": plan["outputs"]}
        gate.retain_outputs_after_attempt(self.root, self.native, output, report)
        self.assertEqual(report["retainedAfterAttempt"]["files"], 11)
        self.assertEqual(report["retainedAfterAttempt"]["missing"], 1)
        with tarfile.open(output / "outputs-after-attempt.tar.gz") as archive:
            self.assertNotIn(missing, archive.getnames())
            self.assertEqual(archive.extractfile(changed).read(), b"new failing member bytes")


if __name__ == "__main__":
    unittest.main(verbosity=2)
