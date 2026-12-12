#!/usr/bin/env python3
"""Exercise saved-host checks using synthetic reports and real Linux CI files."""
import argparse
from copy import deepcopy
from pathlib import Path
import runpy
import shutil
import sys
import tempfile


scripts = Path(__file__).resolve().parents[2] / 'scripts'
sys.path.insert(0, str(scripts))
module = runpy.run_path(str(scripts / 'check-host-replay.py'))
audit, repro = module['audit'], module['repro']


def simulate(root, reference, language, host):
    """Reuse the Linux output bytes. This never qualifies another compiler."""
    original = reference / 'summary.json'
    data = repro.read(original)
    windows = host == 'windows-x86_64'
    data['host'], data['arch'] = ('Windows', 'AMD64') if windows else ('Darwin', host[7:])
    data['linuxReferenceSha256'] = repro.sha(original.read_bytes())
    data['browsers'] = {}
    data['source']['native'] = {k: data['source']['native'][k] for k in ('revision', 'sourceTree')}
    data['runtime'] = {k: dict(sharedSha256=v['sharedSha256']) for k, v in data['runtime'].items()}
    if windows:
        data['unsupported'] = {'cpm': 'Stock Windows omits the CP/M backend (build.py)'}
        data['tools'] = {k + '.exe': data['tools'][k] for k in repro.native_tools(language, True, False)}
        data['cells'] = [c for c in data['cells'] if c['target'] == 'em44']
    for cell in data['cells']:
        target, level = cell['target'], cell['optimize']
        folder = f'{target}-O{level}'
        builds = ['native-1', 'native-2']
        if level < 2:
            builds.extend(['node-1', 'node-2'])
        for build in builds:
            shutil.copytree(reference / folder / build, root / folder / build)
        builds.append('linux-reference')
        imported = root / folder / builds[-1]
        imported.mkdir()
        for name in cell['files']:
            shutil.copyfile(reference / folder / 'native-1' / name, imported / name)
        cell.update(comparisons=[], firstDifference={},
                    executions={name: repro.expected(language, target) for name in builds})
        assert not repro.compare_row(cell, [root / folder / b for b in builds], cell['files'])
    repro.write(root / 'summary.json', data)


def exercise(reference, package):
    revision = repro.read(package / 'manifest.json')['source']['revision']
    rejected = 0
    for host in module['HOSTS']:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for lang in repro.FIXTURES:
                simulate(root / lang, reference / lang, lang, host)
            result = audit(root, reference, package, host, revision)
            windows = host.startswith('windows')
            assert result['comparisons'] == (150 if windows else 468)
            assert result['executionRecords'] == (57 if windows else 114) and result['rerun'] == 0
            path = root / 'pascal' / 'summary.json'
            original = repro.read(path)

            def refuse(change):
                nonlocal rejected
                report = deepcopy(original)
                change(report)
                repro.write(path, report)
                try:
                    audit(root, reference, package, host, revision)
                except ValueError:
                    rejected += 1
                else:
                    raise AssertionError(f'accepted changed replay on {host}: {change}')
                finally:
                    repro.write(path, original)

            refuse(lambda d: d.update(arch='other'))
            refuse(lambda d: d.update(language='c'))
            refuse(lambda d: d.update(nativeEgo=False))
            refuse(lambda d: d.update(linuxReferenceSha256='0' * 64))
            refuse(lambda d: d['source']['native'].update(revision='0' * 40))
            refuse(lambda d: d['tools'].update({'bin/ack.exe' if windows else 'bin/ack': 'a' * 64}))
            refuse(lambda d: d['runtime'].pop('share/ack/cpm/boot.o'))
            refuse(lambda d: d['cells'].pop())
            refuse(lambda d: d['cells'].append(d['cells'][0]))
            refuse(lambda d: d['cells'][0]['executions']['native-1'].update(exitCode=False))
            refuse(lambda d: d['cells'][0]['comparisons'][0].update(equal=1))
            if windows:
                refuse(lambda d: d.update(unsupported={}))
                refuse(lambda d: d['cells'][0].update(target='cpm'))

            # Modify every local EGO copy, including the imported one. Even
            # perfectly consistent local hashes must disagree with Linux.
            dirs = [root / 'pascal/em44-O4' / name for name in ('native-1', 'native-2', 'linux-reference')]
            for directory in dirs:
                f = directory / 'mul.gk'
                f.write_bytes(f.read_bytes()[:-1])

            def rehash(data):
                cell = next(c for c in data['cells'] if c['target'] == 'em44' and c['optimize'] == 4)
                cell.update(comparisons=[], firstDifference={})
                assert not repro.compare_row(cell, dirs, cell['files'])

            refuse(rehash)
    print(f'Synthetic native replay profiles passed, {rejected} inconsistent reports rejected')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('reference', type=Path)
    parser.add_argument('--package', type=Path, required=True)
    args = parser.parse_args()
    exercise(args.reference, args.package)
