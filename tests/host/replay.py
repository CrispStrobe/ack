#!/usr/bin/env python3
"""Exercise saved-host checks using synthetic reports and real Linux CI files."""
import argparse
import base64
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


def exercise_filesystem(package):
    """Repack a damaged filesystem with a matching outer file hash."""
    manifest = repro.read(package / 'manifest.json')
    filesystem = repro.read(package / 'filesystem.json')
    faults = ('startup', 'header', 'rehash', 'extra', 'missing', 'duplicate', 'inventory-duplicate',
              'size', 'native', 'count', 'schema', 'encoding', 'archive', 'unlisted')
    with tempfile.TemporaryDirectory() as tmp:
        candidate = Path(tmp) / 'package'
        shutil.copytree(package, candidate)
        path = candidate / 'filesystem.json'
        repro.package_inputs(candidate, manifest)
        for fault in faults:
            data, altered = deepcopy(filesystem), deepcopy(manifest)
            files, inventory = data['files'], altered['filesystemInventory']
            name = {'startup': 'cpm/boot.o', 'archive': 'em44/libc.a'}.get(fault, 'include/ansi/stdio.h')
            full = '/ack/share/ack/' + name
            row = next(f for f in files if f['path'] == full)
            item = next(f for f in inventory if f['path'] == full)
            if fault in ('startup', 'header', 'rehash', 'archive'):
                payload = bytearray(base64.b64decode(row['data']))
                # The first member date starts after the magic and 14-byte name.
                payload[16 if fault == 'archive' else 0] ^= 1
                row['data'] = base64.b64encode(payload).decode('ascii')
                if fault in ('archive', 'rehash'):
                    item['sha256'] = repro.sha(payload)
            elif fault == 'extra':
                files.append(dict(row, path=full + '.extra'))
            elif fault == 'missing':
                files.remove(row)
            elif fault == 'duplicate':
                files[0] = files[1]
            elif fault == 'inventory-duplicate':
                inventory[0] = inventory[1]
            elif fault == 'size':
                item['bytes'] = float(item['bytes'])
            elif fault == 'native':
                item['nativeSha256'] = '0' * 64
            elif fault == 'count':
                altered['filesystemFileCount'] += 1
            elif fault == 'schema':
                data['schemaVersion'] = True
            elif fault == 'encoding':
                row['data'] = '!'
            elif fault == 'unlisted':
                inventory.remove(item)
            repro.write(path, data)
            outer = next(f for f in altered['files'] if f['path'] == path.name)
            outer.update(sha256=repro.sha(path.read_bytes()), bytes=path.stat().st_size)
            try:
                repro.package_inputs(candidate, altered)
            except ValueError:
                continue
            raise AssertionError(f'accepted inconsistent package filesystem: {fault}')
    print(f'Rejected {len(faults)} inconsistent virtual filesystems')


def exercise_linux(reference, package, revision):
    host = module['LINUX']
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp) / 'relocated'
        shutil.copytree(reference, root)
        receipt = root / 'audit.json'
        receipt.unlink(missing_ok=True)
        report = audit(root, None, package, host, revision)
        assert report['comparisons'] == 612 and report['executionRecords'] == 156
        assert report['rerun'] == 0
        assert report['summarySha256'] == {
            lang: dict(linux=repro.sha((root / lang / 'summary.json').read_bytes()))
            for lang in repro.FIXTURES}

        def reject(*, required=False, ref=None):
            try:
                audit(root, ref, package, host, revision, require_audit=required)
            except ValueError:
                return
            raise AssertionError('accepted an inconsistent Linux replay')

        reject(required=True)
        reject(ref=reference)
        saved = dict(report, rerun=156)
        repro.write(receipt, saved)
        assert audit(root, None, package, host, revision, require_audit=True) == report

        # Windows imports only EM44 but must still verify the full Linux
        # receipt, including the CP/M and browser records.
        windows = Path(tmp) / 'windows'
        for lang in repro.FIXTURES:
            simulate(windows / lang, root / lang, lang, 'windows-x86_64')

        def consumer():
            return audit(windows, root, package, 'windows-x86_64', revision, require_audit=True)

        native = audit(windows, root, package, 'windows-x86_64', revision)
        repro.write(windows / 'audit.json', dict(native, rerun=57))
        assert consumer() == native
        receipt.unlink()
        assert consumer() == native  # Older Linux ZIPs had no receipt.
        stale = deepcopy(saved)
        stale['summarySha256']['modula2']['linux'] = '0' * 64
        for changed in (dict(saved, rerun=155), dict(saved, comparisons=611), stale):
            repro.write(receipt, changed)
            try:
                consumer()
            except ValueError as exc:
                assert str(receipt) in str(exc)
            else:
                raise AssertionError('consumer ignored an inconsistent Linux receipt')
        print('Consumer rejected three inconsistent Linux receipts')

        repro.write(receipt, dict(saved, rerun=155))
        reject()
        repro.write(receipt, saved)
        path = root / 'pascal' / 'summary.json'
        raw = path.read_bytes()
        path.write_bytes(raw + b' ')
        reject()  # Same parsed JSON, different original bytes.
        receipt.unlink()
        original = repro.read(path)
        for key, value in [('nativeEgo', False), ('manifestSha256', '0' * 64), ('language', 'c')]:
            repro.write(path, dict(original, **{key: value}))
            reject()
        path.write_bytes(raw)
        image = root / 'modula2/cpm-O1/webkit-2/program.com'
        image.write_bytes(image.read_bytes()[:-1])
        reject()
    print('Linux replay passed, eight inconsistent inputs rejected')


def exercise(reference, package):
    exercise_filesystem(package)
    revision = repro.read(package / 'manifest.json')['source']['revision']
    exercise_linux(reference, package, revision)
    rejected = 0
    for host in module['CONSUMERS']:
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

            # Simulate the full CI receipt while checking offline. A legacy
            # archive passed above, but an expected receipt must be present.
            receipt = root / 'audit.json'
            saved = dict(result, rerun=result['executionRecords'])

            def refuse_receipt(required=False):
                nonlocal rejected
                try:
                    audit(root, reference, package, host, revision, require_audit=required)
                except ValueError:
                    rejected += 1
                else:
                    raise AssertionError(f'accepted inconsistent CI audit on {host}')

            refuse_receipt(required=True)
            repro.write(receipt, saved)
            assert audit(root, reference, package, host, revision, require_audit=True) == result
            # Only Pascal records em_pc. Cross-language checks cannot detect
            # this substitution without comparing the saved summary digest.
            frontend = 'lib/ack/em_pc' + ('.exe' if windows else '')
            refuse(lambda d: d['tools'].update({frontend: '0' * 64}))
            for changed in (dict(saved, rerun=0), dict(saved, revision='0' * 40),
                            dict(saved, comparisons=float(saved['comparisons']))):
                repro.write(receipt, changed)
                refuse_receipt()
            repro.write(receipt, saved)
            raw = receipt.read_bytes()
            receipt.write_bytes(b'{"rerun": 0,' + raw[1:])
            refuse_receipt()
            receipt.write_bytes(raw[:16])
            refuse_receipt()
            receipt.unlink()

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
