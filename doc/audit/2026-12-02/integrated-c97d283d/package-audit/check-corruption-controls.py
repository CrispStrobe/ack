#!/usr/bin/env python3
"""Exercise the actual old/repaired audit clauses with retained predecessor data.

This is a minimized audit-logic regression, not another compiler execution or a
complete replay of the original Actions artifact. AST extraction preserves the
clauses verbatim without executing either script's artifact-processing entrypoint.
"""

import ast
import copy
import gzip
import hashlib
import json
from pathlib import Path

BASE = Path(__file__).resolve().parent


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def module_code(nodes, filename):
    return compile(ast.fix_missing_locations(ast.Module(nodes, type_ignores=[])), filename, "exec")


def load_clauses(path):
    raw = path.read_bytes()
    tree = ast.parse(raw, filename=str(path))
    namespace = {"require": require}
    keep = []
    for node in tree.body:
        if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name):
            if node.targets[0].id in ("MATRIX_REPORTS", "AVAILABLE_TARGETS", "RUNNER_KINDS"):
                keep.append(node)
        if isinstance(node, ast.FunctionDef) and node.name == "verify_runners":
            keep.append(node)
    exec(module_code(keep, str(path)), namespace)
    execution = [node for node in ast.walk(tree) if isinstance(node, ast.If)
                 and ast.unparse(node.test) == "e['status'] == 'passed'"]
    require(len(execution) == 1, "execution clause shape changed; review extraction")
    namespace["execution_clause"] = module_code(execution[0].body, str(path))
    preflights = [node for node in ast.walk(tree) if isinstance(node, ast.If)
                  and ast.unparse(node.test) == "name in MATRIX_REPORTS"
                  and node.body and isinstance(node.body[0], ast.Assign)
                  and isinstance(node.body[0].targets[0], ast.Name)
                  and node.body[0].targets[0].id == "required"]
    require(len(preflights) <= 1, "matrix preflight shape changed")
    namespace["preflight"] = module_code(preflights[0].body, str(path)) if preflights else None
    completions = [node for node in ast.walk(tree) if isinstance(node, ast.Expr)
                   and isinstance(node.value, ast.Call)
                   and any(isinstance(arg, ast.Constant)
                           and arg.value == "required matrix receipt was not deeply audited"
                           for arg in node.value.args)]
    require(len(completions) <= 1, "matrix completion clause shape changed")
    namespace["completion"] = module_code(completions, str(path)) if completions else None
    old_guards = [node for node in ast.walk(tree) if isinstance(node, ast.If)
                  and "'nativeCells' in d" in ast.unparse(node.test)]
    namespace["old_guard"] = (compile(ast.Expression(old_guards[0].test), str(path), "eval")
                              if old_guards else None)
    namespace["program_sha256"] = sha256(raw)
    return namespace


def outcome(action):
    try:
        observation = action()
        return {"accepted": True, **({"observation": observation} if observation is not None else {})}
    except (RuntimeError, KeyError, TypeError, ValueError) as error:
        return {"accepted": False, "error": str(error)}


def check_execution(gate, cell, runner, fixture):
    if "verify_runners" in gate:
        gate["verify_runners"]({cell["target"]: runner}, [cell["target"]])
    values = dict(gate, cell=cell, e=cell["execution"], d={"runners": {cell["target"]: runner}},
                  matrix_oracles={fixture["id"]: fixture}, name="retained-linux386-control",
                  key=(cell["target"], cell["id"], cell["optimize"]), passes=0)
    exec(gate["execution_clause"], values)
    require(values["passes"] == 1, "positive execution did not reach checked pass")


def check_header(gate, receipt, path):
    values = dict(gate, d=receipt, name=path)
    if gate["preflight"] is not None:
        exec(gate["preflight"], values)
        return {"mandatoryPreflightPresent": True}
    elif gate["old_guard"] is not None:
        # A false old predicate skips all deeper validation of this required
        # report. The later completion probe models the corresponding gap.
        return {"mandatoryPreflightPresent": False, "deepAuditSelected": eval(gate["old_guard"], values)}


def check_completion(gate, paths):
    if gate["completion"] is not None:
        exec(gate["completion"], dict(gate, report={"matrixArtifactAudit": [{"path": p} for p in paths]}))
    return {"completionCheckPresent": gate["completion"] is not None}


def main():
    raw = (BASE / "corruption-control-input.json").read_bytes()
    inputs = json.loads(raw)
    mips_raw = gzip.decompress((BASE / "corruption-control-mips.json.gz").read_bytes())
    require(len(mips_raw) == inputs["mipsReceipt"]["bytes"]
            and sha256(mips_raw) == inputs["mipsReceipt"]["sha256"], "retained MIPS receipt changed")
    mips = json.loads(mips_raw)
    before = load_clauses(BASE / "corruption-control-before.py.txt")
    after = load_clauses(BASE / "audit.py")
    rows = []

    def run(name, action, corrupted):
        previous, current = outcome(lambda: action(before)), outcome(lambda: action(after))
        require(previous["accepted"], name + ": old behavior no longer reproduced")
        require(current["accepted"] is not corrupted, name + ": repaired behavior differs")
        rows.append({"name": name, "corrupted": corrupted, "before": previous, "after": current})

    cell, runner, fixture = inputs["cell"], inputs["runner"], inputs["fixture"]
    run("actual-retained-execution", lambda gate: check_execution(gate, cell, runner, fixture), False)
    wrong = copy.deepcopy(cell)
    wrong["execution"].update(stdout="WRONG OUTPUT\n", guestStdout=fixture["expectedOutput"])
    run("non-PC-guest-stdout-override", lambda gate: check_execution(gate, wrong, runner, fixture), True)
    boot_cell, boot_runner = copy.deepcopy(cell), copy.deepcopy(runner)
    boot_runner["pc86BootLoop"] = True
    boot_cell["execution"].update(exitCode=99, expectedExitCode=None, guestStdout=fixture["expectedOutput"],
                                 bootObservation={"reachedBootTerminalLoop": True,
                                                  "bodyHex": fixture["expectedOutput"].encode().hex(),
                                                  "inputFlagsBefore": 0, "inputFlagsAfter": 0})
    run("non-PC-boot-loop-exit-override", lambda gate: check_execution(gate, boot_cell, boot_runner, fixture), True)
    crlf_cell, crlf_runner = copy.deepcopy(cell), copy.deepcopy(runner)
    crlf_runner["normalizeCRLF"] = True
    crlf_cell["execution"]["stdout"] = fixture["expectedOutput"].replace("\n", "\r\n")
    run("unexpected-Linux-newline-normalization", lambda gate: check_execution(gate, crlf_cell, crlf_runner, fixture), True)
    wrong_runner = {**runner, "kind": "pc86-bios"}
    run("wrong-runner-kind", lambda gate: check_execution(gate, cell, wrong_runner, fixture), True)
    run("actual-MIPS-required-fields", lambda gate: check_header(gate, mips, inputs["mipsReceipt"]["path"]), False)
    for field in ("nativeCells", "compilerSource", "nativeToolchain"):
        broken = copy.deepcopy(mips)
        del broken[field]
        run("missing-MIPS-" + field,
            lambda gate, broken=broken: check_header(gate, broken, inputs["mipsReceipt"]["path"]), True)
    paths = sorted(after["MATRIX_REPORTS"])
    run("all-required-reports-deeply-checked", lambda gate: check_completion(gate, paths), False)
    missing = [path for path in paths if path != inputs["mipsReceipt"]["path"]]
    run("MIPS-report-present-but-deep-audit-omitted", lambda gate: check_completion(gate, missing), True)
    report = {"schemaVersion": 1, "status": "passed", "sourceOfRetainedRow": inputs["source"],
              "scope": "Minimized actual audit clauses and source-identified prior receipt data; no full artifact or compiler rerun",
              "beforeEvidenceCommit": "d8941f86474fbb8c7ee957fa9447ad774bfc5d63",
              "beforeProgramSha256": before["program_sha256"], "afterProgramSha256": after["program_sha256"],
              "inputSha256": sha256(raw), "mipsReceiptSha256": sha256(mips_raw),
              "controls": rows, "positiveControls": sum(not r["corrupted"] for r in rows),
              "falseAcceptancesRejected": sum(r["corrupted"] for r in rows)}
    (BASE / "corruption-controls.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({key: report[key] for key in ("status", "positiveControls", "falseAcceptancesRejected")}, indent=2))


if __name__ == "__main__":
    main()
