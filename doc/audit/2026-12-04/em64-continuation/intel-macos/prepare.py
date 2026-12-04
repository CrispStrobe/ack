#!/usr/bin/env python3
"""Prepare an isolated Intel Mac qualification using unchanged ef95 commands."""
import hashlib
import json
from pathlib import Path
import re
import subprocess
import yaml

SOURCE = 'ef95f1f1e092f2700339b171aa474db5e7d28e6e'
TREE = '6981177a6beee1dd58b50bb9bcc356c81c610909'
BRANCH = 'ci/macos-intel-ef95-20261204'
ROOT = Path('/workspace/scratch/a1144f71c494/ack-macos-intel')
OUT = Path(__file__).resolve().parent
ORIGINAL = subprocess.check_output(['git', '-C', str(ROOT), 'show', SOURCE + ':.github/workflows/ccpp.yml']).decode()
historical = (ROOT / 'doc/audit/2026-12-02/runtime-archive-order/integrated-main-4c9ee7a2/native-hosts/intel-retry/workflow.yml').read_text()
prelude = historical[historical.index('    - name: Verify and record clean pinned source'):historical.index('    - name: brew')]
ending = historical[historical.index('    - name: Preserve pinned source and Intel host receipt'):]
for before, after in [('4c9ee7a2d19df66f12568a034bdc3f3c14e91806', SOURCE),
                      ('e27db8a8af3c55047fb039f924e5cc19737e8903', TREE),
                      ('ci/macos-intel-4c9ee7a2-20261202', BRANCH),
                      ('4c9ee7a2', 'ef95f1f1')]:
    prelude = prelude.replace(before, after)
    ending = ending.replace(before, after)
old_host_check = '''        if any(checks[key]["stdout"] == "1" for key in ("arm64_capable", "rosetta_translated")):
            failures.append("Apple Silicon or Rosetta detected")
'''
new_host_check = '''        for key, oid in (("arm64_capable", "hw.optional.arm64"),
                         ("rosetta_translated", "sysctl.proc_translated")):
            observation = checks[key]
            explicit_zero = (observation["exit_code"] == 0
                             and observation["stdout"] == "0"
                             and observation["stderr"] == "")
            absent_oid = (observation["exit_code"] == 1
                          and observation["stdout"] == ""
                          and observation["stderr"] == "sysctl: unknown oid '" + oid + "'")
            if not (explicit_zero or absent_oid):
                failures.append("Apple Silicon, Rosetta or unclassified host observation: " + key)
'''
assert prelude.count(old_host_check) == 1
prelude = prelude.replace(old_host_check, new_host_check)

job = ORIGINAL[ORIGINAL.index('  build-macos:\n'):ORIGINAL.index('  build-windows:\n')]
job = '\n'.join(line for line in job.splitlines() if not line.startswith('    if:')) + '\n'
job = job.replace('runs-on: macos-latest', 'runs-on: macos-15-intel')
job = job.replace('timeout-minutes: 30', 'timeout-minutes: 60')
job = job.replace('    - name: brew\n', '      with:\n        ref: ' + SOURCE + '\n' + prelude + '    - name: brew\n', 1)
make_start = job.index('    - name: make\n')
make_end = job.index('    - name: Preserve optimizer binary-output regression', make_start)
original_commands = job[make_start:make_end].split('      run: |\n', 1)[1]
commands = [line[8:] for line in original_commands.splitlines() if line.strip()]
assert len(commands) == 21
wrapper = '''    - name: make
      shell: bash
      timeout-minutes: 55
      run: |
        set -euo pipefail
        qualification_dir="$RUNNER_TEMP/ack-intel-macos-qualification"
        mkdir -p "$qualification_dir"
        cat > "$qualification_dir/build-and-regressions.sh" <<'ACK_COMMANDS'
''' + ''.join('        ' + command + '\n' for command in commands) + '''        ACK_COMMANDS
        bash -e -o pipefail -x "$qualification_dir/build-and-regressions.sh" 2>&1 \\
          | tee "$qualification_dir/build-and-regressions.log"
'''
job = job[:make_start] + wrapper + job[make_end:]
header = '''name: ACK Intel macOS qualification (ef95f1f1)

# Isolated qualification overlay; do not merge this branch into main.
# Every build/test uses the exact clean ef95 source checked out below.
env:
  PYTHONPATH: ${{ github.workspace }}/.obj/python-deps

concurrency:
  group: ${{ github.workflow }}-${{ github.head_ref || github.ref }}
  cancel-in-progress: true

on:
  push:
    branches:
    - ci/macos-intel-ef95-20261204

permissions:
  contents: read

jobs:
'''
workflow = '\n'.join(line.rstrip() for line in (header + job + ending).splitlines()) + '\n'
workflow_path = ROOT / '.github/workflows/ccpp.yml'
workflow_path.write_text(workflow)
(OUT / 'workflow.yml').write_text(workflow)
(OUT / 'build-and-regressions.sh').write_text('\n'.join(commands) + '\n')

manual_only = []
for path in sorted((ROOT / '.github/workflows').glob('*.yml')):
    if path == workflow_path:
        continue
    original = path.read_text()
    start = re.search(r'(?m)^on:\s*\n', original)
    assert start, path
    end = re.search(r'(?m)^[A-Za-z][A-Za-z_-]*:', original[start.end():])
    assert end, path
    end_offset = start.end() + end.start()
    replacement = original[:start.start()] + 'on:\n  workflow_dispatch:\n\n' + original[end_offset:]
    path.write_text(replacement)
    before, after = yaml.safe_load(original), yaml.safe_load(replacement)
    before.pop(True); after.pop(True)
    assert before == after, path
    manual_only.append(str(path.relative_to(ROOT)))

parsed = yaml.safe_load(workflow)
assert parsed[True] == {'push': {'branches': [BRANCH]}}
assert set(parsed['jobs']) == {'build-macos'}
steps = parsed['jobs']['build-macos']['steps']
assert steps[0]['with']['ref'] == SOURCE
old_steps = yaml.safe_load(ORIGINAL)['jobs']['build-macos']['steps']
old_commands = next(s['run'] for s in old_steps if s.get('name') == 'make').splitlines()
assert commands == old_commands
old_by_name = {s['name']: s for s in old_steps if 'name' in s and s['name'] != 'make'}
for name, step in old_by_name.items():
    assert next(s for s in steps if s.get('name') == name) == step, name
for i, step in enumerate(steps):
    if 'run' in step:
        subprocess.run(['bash', '-n'], input=step['run'].encode(), check=True)
        if step['run'].startswith("python3 - <<'PY'\n"):
            compile(step['run'].split('\n', 1)[1].rsplit('\nPY', 1)[0], 'source-host-receipt', 'exec')
result = {'schemaVersion': 1, 'status': 'prepared-not-executed', 'source': SOURCE,
          'sourceTree': TREE, 'isolatedBranch': BRANCH, 'runnerLabel': 'macos-15-intel',
          'jobMinutes': 60, 'buildStepMinutes': 55,
          'originalMacCommands': commands, 'exactCommandCount': len(commands),
          'otherOriginalNamedStepsUnchanged': list(old_by_name),
          'manualOnlyOtherWorkflows': manual_only,
          'originalWorkflowSha256': hashlib.sha256(ORIGINAL.encode()).hexdigest(),
          'isolatedWorkflowSha256': hashlib.sha256(workflow.encode()).hexdigest(),
          'scope': 'Isolated current-source Intel macOS qualification. Original queued PR job remains separate; no Apple Silicon or whole desktop milestone claim.'}
(OUT / 'preflight.json').write_text(json.dumps(result, indent=2) + '\n')
print(json.dumps(result, indent=2))
