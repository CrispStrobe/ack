#!/usr/bin/env python3
"""Controlled i51 backend A/B test with identical fresh runtime libraries."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess

p = argparse.ArgumentParser()
p.add_argument('--repo', type=Path, required=True)
p.add_argument('--runner', type=Path, required=True)
p.add_argument('--output', type=Path, required=True)
args = p.parse_args()
repo = args.repo.resolve()
out = args.output.resolve()
runner = args.runner.resolve()
out.mkdir(parents=True, exist_ok=True)
digest = lambda path: hashlib.sha256(Path(path).read_bytes()).hexdigest()
after_stage = repo / '.obj/staging'
before_stage = out / 'before-stage'
platforms = {'stc12': 0, 'stc15': 1, 'stc89': 2, 'stc15w': 3, 'mcs51': 2}
opts = ['-O0', '-O', '-O2', '-O3']
if before_stage.exists():
    raise SystemExit('refusing to overwrite an existing A/B staging tree')
shutil.copytree(after_stage, before_stage)
for target in platforms:
    shutil.copy2(out / 'before-be', before_stage / 'lib/ack' / target / 'be')
stage_diff = []
for f in sorted(after_stage.rglob('*')):
    if f.is_file():
        rel = f.relative_to(after_stage)
        if digest(f) != digest(before_stage / rel):
            stage_diff.append(str(rel))
expected_diff = sorted('lib/ack/' + t + '/be' for t in platforms)
assert sorted(stage_diff) == expected_diff, stage_diff

control = out / 'nonvolatile-control.c'
control.write_text('''#include <setjmp.h>
#include "test.h"
static jmp_buf env;
int unchanged_parameter(int value)
{
    if (setjmp(env) == 0) {
        if (value != 5) return -1;
        longjmp(env, 1);
    }
    return value + value + value;
}
int main(void)
{
    ASSERT(unchanged_parameter(5) == 15);
    finished();
    return 0;
}
''')

report = {
    'schemaVersion': 1,
    'status': 'running',
    'beforeSource': '86472a9116c6750db79524a144ba7e86c5a5f254',
    'afterSource': subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=repo, text=True).strip(),
    'afterTree': subprocess.check_output(['git', 'rev-parse', 'HEAD^{tree}'], cwd=repo, text=True).strip(),
    'trackedDirtyState': subprocess.check_output(['git', 'status', '--porcelain', '--untracked-files=no'], cwd=repo, text=True),
    'scope': 'before and after i51 backends; identical freshly built fixed-source runtime libraries and compiler stages',
    'stageDifferencePaths': stage_diff,
    'beforeBackendSha256': digest(out / 'before-be'),
    'afterBackendSha256': digest(after_stage / 'lib/ack/stc12/be'),
    'runnerSource': 'df59238dbd557083b1270a1f8d615099431b722a',
    'runnerSha256': digest(runner),
    'runnerAdapterSha256': digest(repo / 'scripts/stc12-run/emu8051-run.c'),
    'fixtureSha256': digest(repo / 'mach/i51/tests/setjmpvolatile.c'),
    'controlSha256': digest(control),
    'harnessSha256': digest(__file__),
    'platforms': platforms,
    'optimizationFlags': opts,
    'cases': [],
}
def save():
    (out / 'qualification.json').write_text(json.dumps(report, indent=2) + '\n')

def command(argv, cwd, env=None, timeout=90):
    run = subprocess.run([str(a) for a in argv], cwd=cwd, env=env,
                         input=b'', capture_output=True, timeout=timeout)
    return run, {'command': [str(a) for a in argv], 'exitCode': run.returncode,
                 'stdout': run.stdout.decode('utf-8', 'backslashreplace'),
                 'stdoutHex': run.stdout.hex(),
                 'stderr': run.stderr.decode('utf-8', 'backslashreplace')}

save()
for target, part in platforms.items():
    td = out / 'cases' / target
    td.mkdir(parents=True, exist_ok=True)
    after_env = dict(os.environ, ACKDIR=str(after_stage))
    test_object = td / 'test.o'
    run, build_test = command([after_stage / 'bin/ack', '-m' + target, '-O', '-c', '-o',
                              test_object, repo / 'tests/plat/lib/test.c'], td, after_env)
    if run.returncode:
        report['status'] = 'test-support-build-failed'; report['failure'] = build_test; save()
        raise SystemExit('test support compilation failed')
    for opt in opts:
        for scenario, fixture in [('volatile', repo / 'mach/i51/tests/setjmpvolatile.c'),
                                  ('nonvolatile', control)]:
            for mode, stage in [('before', before_stage), ('after', after_stage)]:
                cell = td / opt.removeprefix('-') / scenario / mode
                cell.mkdir(parents=True, exist_ok=True)
                env = dict(os.environ, ACKDIR=str(stage))
                image = cell / 'program.ihx'
                compile_args = [stage / 'bin/ack', '-m' + target, opt,
                                '-I' + str(repo / 'tests/plat/lib'), '-o', image, fixture, test_object]
                built, build = command(compile_args, cell, env)
                row = {'platform': target, 'part': part, 'optimization': opt,
                       'scenario': scenario, 'backend': mode, 'compile': build,
                       'testObjectSha256': digest(test_object)}
                report['cases'].append(row)
                if built.returncode:
                    row['status'] = 'compile-failed'; save(); print(target,opt,scenario,mode,row['status'],flush=True)
                    continue
                row['imageSha256'] = digest(image)
                row['imagePath'] = str(image.relative_to(out))
                executed, run = command([runner, '-p', str(part), '-n', '200000000', image], cell)
                row['run'] = run
                success = executed.returncode == 0 and b'@@FINISHED\n' in executed.stdout and b'@@FAIL' not in executed.stdout
                row['status'] = 'pass' if success else 'runtime-failed'
                save()
                print(target,opt,scenario,mode,row['status'],repr(run['stdout']),flush=True)

rows = report['cases']
reg_before = [r for r in rows if r['scenario']=='volatile' and r['backend']=='before']
reg_after = [r for r in rows if r['scenario']=='volatile' and r['backend']=='after']
controls = [r for r in rows if r['scenario']=='nonvolatile']
control_bytes = []
for target in platforms:
    for opt in opts:
        pair = [r for r in controls if r['platform']==target and r['optimization']==opt]
        equal = len(pair)==2 and all(r['status']=='pass' for r in pair) and pair[0]['imageSha256']==pair[1]['imageSha256']
        control_bytes.append({'platform':target,'optimization':opt,'equal':equal})
report['unchangedControlImages'] = control_bytes
report['summary'] = {
    'beforeRegressionFailures': sum(r['status']=='runtime-failed' for r in reg_before),
    'beforeRegressionCases': len(reg_before),
    'afterRegressionPasses': sum(r['status']=='pass' for r in reg_after),
    'afterRegressionCases': len(reg_after),
    'nonvolatileControlPasses': sum(r['status']=='pass' for r in controls),
    'nonvolatileControlCases': len(controls),
    'unchangedControlImages': sum(r['equal'] for r in control_bytes),
}
ok = (len(reg_before)==20 and all(r['status']=='runtime-failed' for r in reg_before)
      and len(reg_after)==20 and all(r['status']=='pass' for r in reg_after)
      and len(controls)==40 and all(r['status']=='pass' for r in controls)
      and all(r['equal'] for r in control_bytes))
report['status'] = 'pass' if ok else 'failed'
save()
print(json.dumps({'status':report['status'], **report['summary']}, indent=2),flush=True)
raise SystemExit(0 if ok else 1)
