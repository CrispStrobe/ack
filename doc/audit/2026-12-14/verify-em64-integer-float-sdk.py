#!/usr/bin/env python3
"""Verify the three original push artifacts and replay the installed SDK.

Run from the clean PR head. The input directory contains the retained
metadata JSON and sdk.zip, package-check.zip and em64-ci.zip from GitHub.
Only the SDK is extracted. No core payloads are written to this receipt.
"""
import argparse
import hashlib
import json
from pathlib import Path
import runpy
import subprocess
import sys
import tarfile
import zipfile

HERE = Path(__file__).resolve().parent
HEAD = '43dbe8b8d5b81f66382e52811fa1d7e5b69a3aab'
TREE = '8234011b8c78cc3270e6def467912de85f922091'
RUN = 49177342027
NATIVE = runpy.run_path(str(HERE / 'verify-em64-integer-float-native.py'))
need, digest, sha = (NATIVE[k] for k in ('require', 'digest', 'sha'))


def read(path):
    return json.loads(path.read_bytes())


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('artifacts', type=Path)
    p.add_argument('output', type=Path)
    args = p.parse_args()
    folder, out = args.artifacts.resolve(), args.output.resolve()
    out.mkdir(parents=True, exist_ok=False)
    meta = read(folder / 'em64-integer-float-sdk-metadata.json')
    job = meta['job']
    need(meta['run']['id'] == job['run_id'] == RUN and meta['run']['conclusion'] == 'success'
         and job['name'] == 'build-linux' and job['conclusion'] == 'success'
         and all(s['conclusion'] == 'success' for s in job['steps']), 'full push gate')
    need({'Check exact64 EM constants and comparisons', 'Package the Linux compiler',
          'Verify the native Linux package identity offline', 'Qualify the extracted Linux package'}
         <= {s['name'] for s in job['steps']}, 'missing qualification steps')
    need(NATIVE['git']('rev-parse','HEAD').decode().strip() == HEAD and NATIVE['tree'](HEAD) == TREE,
         'run from exact source checkout')
    source_hash, source_files = NATIVE['inventory'](HEAD)
    artifacts = {}
    for kind, prefix in [('sdk','ack-linux'), ('package-check','ack-package-check'), ('em64-ci','ack-em64-linux')]:
        info = meta['artifacts'][kind]
        archive = folder / (kind + '.zip')
        need(info['workflow_run']['id'] == RUN and info['workflow_run']['head_sha'] == HEAD
             and info['name'] == prefix + '-' + HEAD, kind + ' provenance')
        need(archive.stat().st_size == info['size_in_bytes'] and
             'sha256:' + sha(archive.read_bytes()) == info['digest'], kind + ' ZIP integrity')
        with zipfile.ZipFile(archive) as z:
            need(len(set(z.namelist())) == len(z.namelist()), 'duplicate path')
        artifacts[kind] = {k:info[k] for k in ('id','name','size_in_bytes','digest')}

    stem = 'ack-' + HEAD + '-linux-x86_64'
    with zipfile.ZipFile(folder / 'sdk.zip') as z:
        for suffix in ('.sha256','.manifest.json','.tar.gz'):
            (out / (stem + suffix)).write_bytes(z.read(stem + suffix))
    path = out / (stem + '.manifest.json')
    manifest = read(path)
    identity = runpy.run_path('scripts/verify-native-package.py')['verify'](path, HEAD, 'linux-x86_64')
    need(manifest['sourceTree'] == TREE and
         manifest['sourceCommitTime'] == NATIVE['git']('show','-s','--format=%cI',HEAD).decode().strip(),
         'SDK source identity')
    with tarfile.open(out / identity['artifact']) as t:
        names = t.getnames()
        need(len(set(names)) == len(names) and all(Path(n).parts[0] == 'ack' and
             '..' not in Path(n).parts for n in names), 'invalid installation path')
        t.extractall(out, filter='data')
    sdk = out / 'ack'
    need(read(sdk / 'SOURCE.json') == {k:v for k,v in manifest.items() if k != 'artifact'}, 'embedded source')
    installation = []
    for f in sorted(sdk.rglob('*')):
        name = f.relative_to(sdk).as_posix()
        if f.is_symlink():
            installation.append([name,'symlink',str(f.readlink())])
        elif f.is_file():
            installation.append([name,f.stat().st_mode & 0o777,sha(f.read_bytes())])
    runtime = runpy.run_path('scripts/linux_runtime.py')
    inventory = runtime['inventory'](sdk)
    runtime['check_release_baseline'](inventory)
    with zipfile.ZipFile(folder / 'package-check.zip') as z:
        summary = json.loads(z.read('summary.json'))
        need(summary['revision'] == HEAD and summary['sourceTree'] == TREE and
             summary['manifestSha256'] == sha(path.read_bytes()) and summary['archiveSha256'] == identity['sha256']
             and summary['success'] and summary['stagingHidden'] and summary['stagingRestored'], 'relocation')
        need(summary['compilerInstallation'] == dict(fileCount=len(installation), sha256=digest(installation)),
             'extracted installation differs')
        need(summary['linuxRuntime'] == manifest['linuxRuntime'] == inventory, 'runtime inventory')
        executed = 0
        for r in summary['checks']:
            label = '-'.join([r['platform'],r['languageSuffix'],'O6' if r['optimization'] else 'default'])
            compile_log = json.loads(z.read(label + '-compile.json'))
            need(r['success'] and r['compileReturncode'] == compile_log['returncode'] == 0
                 and not compile_log['timedOut'], 'failed relocated compile')
            if r['stage'] == 'executed-output-checked':
                run = json.loads(z.read(label + '-execute.json'))
                need(r['executionReturncode'] == run['returncode'] == 0 and not run['timedOut']
                     and r['actualStdout'] == run['stdout'] == 'ACK smoke ok\n'
                     and not r['actualStderr'] and not run['stderr'], 'relocated execution')
                executed += 1
            else:
                need(r['stage'] == 'linked' and r['platform'] in ('cpm','msdos86'), 'unknown check')
        need(len(summary['checks']) == 32 and executed == 16, 'relocation coverage')

    def verify(report, reader):
        src = report['sourceCheckout']
        need(report['status'] == 'passed' and report['sourceAtEnd'] == src and
             src['sha256'] == source_hash and src['revision'] == HEAD
             and not src['dirty'] and not src['changedPaths'], 'source mismatch')
        tools = {Path(k).name:v for k,v in report['tools'].items()}
        need(set(tools) == {'em_int','em_ass','em_encode','em_decode','em_opt','em_opt2'}
             and all(sha((sdk / 'lib/ack' / k).read_bytes()) == v for k,v in tools.items()), 'tool hash')
        return NATIVE['verify_report'](report, reader, baseline=False)

    with zipfile.ZipFile(folder / 'em64-ci.zip') as z:
        hosted_bytes = z.read('em64-integer-float/qualification.json')
        hosted = json.loads(hosted_bytes)
        observed = verify(hosted, lambda name: z.read('em64-integer-float/' + name))
    replay = out / 'replay'
    subprocess.run([sys.executable,'-B','tests/wide-integers/em64-integer-float.py',
                    '--staging',sdk,'--output',replay],check=True)
    installed = read(replay / 'qualification.json')
    need(verify(installed, lambda name: (replay / name).read_bytes()) == observed, 'coverage mismatch')
    for key in ('oracles','fixtures','runtimeCases'):
        need(hosted[key] == installed[key], 'different ' + key)
    subprocess.run([sys.executable,'-B',HERE / 'verify-em64-integer-float-frontend.py',
                    '--sdk',sdk,'--output',out / 'frontend'],check=True)
    frontend = read(out / 'frontend/frontend.json')
    receipt = dict(status='passed', revision=HEAD, tree=TREE, run=RUN, job=job['id'], steps=len(job['steps']),
                   sourceInventorySha256=source_hash, sourceFiles=source_files, artifacts=artifacts,
                   package=identity, installation=summary['compilerInstallation'], tools=len(inventory['tools']),
                   originalLinked=len(summary['checks']), originalExecuted=executed, frontend=frontend,
                   hostedReportSha256=sha(hosted_bytes), verifiedInstalledTools={Path(k).name:v for k,v in installed['tools'].items()},
                   runtimeContractsSha256=digest(installed['runtimeCases']),fixturesSha256=digest(installed['fixtures']),
                   identicalHostedAndInstalled=True, conversion=observed)
    (out / 'em64-integer-float-sdk.json').write_text(json.dumps(receipt,indent=2)+'\n')
    print('Installed SDK verification passed')

if __name__ == '__main__':
    main()
