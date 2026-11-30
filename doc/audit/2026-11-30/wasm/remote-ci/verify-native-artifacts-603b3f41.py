#!/usr/bin/env python3
"""Verify downloaded native artifacts for the 603b3f41 Wasm closeout.

Run from the candidate checkout, or pass --root. Provider metadata and ZIPs
reside in .obj/wasm/remote-ci. This checks bytes and recorded qualification;
it does not rerun the downloaded native compiler or install Windows software.
"""
import argparse
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import posixpath
import stat
import subprocess
import tarfile
import zipfile

REVISION = '603b3f410639a3bb4ccc59b13aa9ffb84776f6a6'
TREE = '0ea73a8352316cfca8dea615e210f4c29555a65a'
WINDOWS_REVISION = 'b717e5a046daa9ab3452b6d233296e6f13867776'


def sha(data):
    return hashlib.sha256(data).hexdigest()


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def safe(name):
    return (bool(name) and not PurePosixPath(name).is_absolute()
            and '\\' not in name
            and all(x not in ('', '.', '..') for x in name.split('/')))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path)
    args = parser.parse_args()
    root = (args.root or Path(subprocess.check_output(
        ['git', 'rev-parse', '--show-toplevel'], text=True).strip())).resolve()
    out = root / '.obj/wasm/remote-ci'
    metadata_path = out / 'native-artifact-metadata-603b3f41.json'
    metadata = json.loads(metadata_path.read_text())
    git = lambda *a: subprocess.check_output(['git', *a], cwd=root, text=True).strip()
    require(git('rev-parse', 'HEAD') == REVISION, 'wrong source revision')
    require(git('rev-parse', 'HEAD^{tree}') == TREE, 'wrong source tree')
    require(not git('status', '--porcelain'), 'source checkout is dirty')
    require(metadata['sourceRevision'] == REVISION and metadata['sourceGitTree'] == TREE,
            'metadata source identity')
    require(metadata['windowsCheckoutRevision'] == WINDOWS_REVISION,
            'metadata Windows checkout identity')
    records = []
    bundles = {}
    for item in metadata['artifacts']:
        provider = item['provider']
        require(provider['workflow_run']['head_sha'] == REVISION, 'provider head SHA')
        require(provider['workflow_run']['id'] ==
                (46413313108 if item['role'] == 'windows' else 46413249438), 'provider run identity')
        path = out / item['file']
        require(path.parent == out, 'provider file must be a basename')
        data = path.read_bytes()
        require(len(data) == provider['size_in_bytes'], 'provider archive length')
        require('sha256:' + sha(data) == provider['digest'], 'provider archive digest')
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            names = z.namelist()
            require(len(names) == len(set(names)) and z.testzip() is None,
                    'provider ZIP uniqueness/CRC')
            require(all(safe(i.filename) and not i.is_dir()
                        and not stat.S_ISLNK(i.external_attr >> 16) for i in z.infolist()),
                    'provider ZIP path/type')
            bundles[item['role']] = {name: z.read(name) for name in names}
        records.append({'artifactId': provider['id'], 'name': provider['name'],
                        'bytes': len(data), 'sha256': sha(data),
                        'providerDigestMatches': True, 'crc': 'passed',
                        'entries': len(names), 'runId': provider['workflow_run']['id']})
    require(set(bundles) == {'linux', 'package-check', 'z80-parity', 'windows'},
            'required native artifacts missing')

    def package(role, expected_revision):
        bundle = bundles[role]
        manifests = [n for n in bundle if n.endswith('.manifest.json')]
        sums = [n for n in bundle if n.endswith('.sha256')]
        require(len(bundle) == 3 and len(manifests) == len(sums) == 1,
                role + ' package entry count')
        raw = bundle[manifests[0]]
        manifest = json.loads(raw)
        require((manifest['revision'], manifest['sourceTree']) == (expected_revision, TREE),
                role + ' package source identity')
        artifact = manifest['artifact']
        data = bundle[artifact['filename']]
        require(len(data) == artifact['bytes'] and sha(data) == artifact['sha256'],
                role + ' inner package identity')
        checksums = {}
        for line in bundle[sums[0]].decode().splitlines():
            checksum, name = line.split('  ', 1)
            require(name in bundle and sha(bundle[name]) == checksum,
                    role + ' checksum file mismatch')
            checksums[name] = checksum
        require(set(checksums) == {manifests[0], artifact['filename']},
                role + ' incomplete checksum coverage')
        (out / (role + '-package-manifest-603b3f41.json')).write_bytes(raw)
        return manifest, raw, data

    linux, linux_raw, linux_tar = package('linux', REVISION)
    windows, windows_raw, installer = package('windows', metadata['windowsCheckoutRevision'])
    require(linux['host'] == 'linux-x86_64' and windows['host'] == 'windows-x86_64',
            'package host identities')
    require(installer[:2] == b'MZ', 'installer header')
    files = []
    seen = set()
    verified_provenance = set()
    with tarfile.open(fileobj=io.BytesIO(linux_tar), mode='r:gz') as archive:
        for member in archive:
            name = member.name
            require(safe(name) and name not in seen and
                    (name == 'ack' or name.startswith('ack/')), 'tar path/uniqueness')
            seen.add(name)
            relative = name[4:]
            if member.isdir():
                continue
            if member.issym():
                target = posixpath.normpath(posixpath.join(posixpath.dirname(name), member.linkname))
                require(not PurePosixPath(member.linkname).is_absolute() and
                        '\\' not in member.linkname and target.startswith('ack/'),
                        'tar symlink target escapes installation')
                files.append([relative, 'symlink', member.linkname])
                continue
            require(member.isfile(), 'unexpected tar member type')
            contents = archive.extractfile(member).read()
            files.append([relative, member.mode & 0o777, sha(contents)])
            if relative == 'SOURCE.json':
                embedded = json.loads(contents)
                require(all(embedded[k] == linux[k] for k in
                            ('revision', 'sourceTree', 'host', 'version')), 'embedded source identity')
                verified_provenance.add(relative)
            if relative == 'share/doc/ack/Copyright':
                require(contents == (root / 'Copyright').read_bytes(), 'packaged license identity')
                verified_provenance.add(relative)
            if relative == 'share/doc/ack/SOURCE.txt':
                require(('Git revision: ' + REVISION + '\n').encode() in contents and
                        ('Git tree: ' + TREE + '\n').encode() in contents,
                        'packaged source notice identity')
                verified_provenance.add(relative)
    require(verified_provenance == {'SOURCE.json', 'share/doc/ack/Copyright', 'share/doc/ack/SOURCE.txt'},
            'missing embedded source/license files')
    files.sort(key=lambda x: x[0])
    inventory = {'fileCount': len(files),
                 'sha256': sha(json.dumps(files, separators=(',', ':')).encode())}
    summary_raw = bundles['package-check']['summary.json']
    summary = json.loads(summary_raw)
    require((summary['revision'], summary['sourceTree']) == (REVISION, TREE),
            'relocation source identity')
    require(summary['archiveSha256'] == linux['artifact']['sha256'] and
            summary['manifestSha256'] == sha(linux_raw), 'relocation/package identity')
    require(summary['compilerInstallation'] == inventory, 'full installation inventory')
    require(summary['success'] and summary['stagingHidden'] and summary['stagingRestored'],
            'relocation outcome/staging state')
    checks = summary['checks']
    expected_cells = {(target, suffix, flags) for target in
                      ('linux386', 'linux68k', 'msdos86', 'cpm')
                      for suffix in ('c', 'p', 'mod', 'bas') for flags in ((), ('-O6',))}
    cell_key = lambda c: (c['platform'], c['languageSuffix'], tuple(c['optimization']))
    require({cell_key(c) for c in checks} == expected_cells, 'exact relocation cell coverage')
    require(len(checks) == 32 and all(c['success'] and c['compileReturncode'] == 0 for c in checks),
            'relocation compile/link checks')
    executed = [c for c in checks if c['stage'] == 'executed-output-checked']
    require(len(executed) == 16 and all(c['executionReturncode'] == 0 and
            c['expectedStdout'] == c['actualStdout'] == 'ACK smoke ok\n' and
            c['actualStderr'] == '' for c in executed), 'relocation output checks')
    require({cell_key(c) for c in executed} == {c for c in expected_cells
            if c[0] in ('linux386', 'linux68k')}, 'exact executed target coverage')
    require(set(summary['sources']) == {'c', 'p', 'mod', 'bas'}, 'exact source fixture coverage')
    for suffix, source in summary['sources'].items():
        require(source['sha256'] == sha((root / 'examples/brickwright' /
                                       ('smoke.' + suffix)).read_bytes()), 'relocation fixture hash')
    details = bundles['package-check']
    detail_names = {'summary.json', 'linux386-version.json', 'linux68k-version.json'}
    for cell in checks:
        target, suffix, flags = cell_key(cell)
        name = target + '-' + suffix + '-' + ('O6' if flags else 'default')
        compile_name = name + '-compile.json'
        detail_names.add(compile_name)
        compiled = json.loads(details[compile_name])
        require(compiled['returncode'] == cell['compileReturncode'] == 0 and
                not compiled['timedOut'], 'detailed compile outcome')
        expected_command = [summary['workspace'] + '/ack/bin/ack', '-m' + target]
        expected_command += ['-ansi'] if suffix == 'c' else []
        expected_command += list(flags) + ['-o', cell['binaryPath'], summary['sources'][suffix]['path']]
        require(compiled['command'] == expected_command and
                cell['binaryPath'] == summary['workspace'] + '/work/' + name,
                'detailed compile input/output identity')
        if target in ('linux386', 'linux68k'):
            execute_name = name + '-execute.json'
            detail_names.add(execute_name)
            run = json.loads(details[execute_name])
            require(run['command'] == [summary['runners'][target]['executable'], cell['binaryPath']],
                    'detailed execution command identity')
            require(run['returncode'] == cell['executionReturncode'] == 0 and not run['timedOut']
                    and run['stdout'] == cell['actualStdout'] == 'ACK smoke ok\n'
                    and run['stderr'] == cell['actualStderr'] == '', 'detailed execution outcome')
        else:
            require(cell['stage'] == 'linked', 'compile-only target mislabeled')
    for target in ('linux386', 'linux68k'):
        version = json.loads(details[target + '-version.json'])
        require(version['command'] == [summary['runners'][target]['executable'], '--version']
                and version['returncode'] == 0 and not version['timedOut']
                and version['stdout'].splitlines()[0] == summary['runners'][target]['version'],
                'runner version record identity')
    require(set(details) == detail_names, 'relocation detail inventory')
    (out / 'linux-package-qualification-603b3f41.json').write_bytes(summary_raw)

    parity_raw = bundles['z80-parity']['z80bench-parity.json']
    parity = json.loads(parity_raw)
    require(parity['revision'] == REVISION and not parity['dirty'] and parity['passed'],
            'Z80 parity source/outcome')
    require(len(parity['results']) == 5, 'Z80 parity fixture count')
    require({r['fixture'] for r in parity['results']} ==
            {'intops.c', 'ports.c', 'sums.p', 'sums.mod', 'sums.bas'}, 'exact Z80 fixture coverage')
    require(parity['inputByte'] == 0x5a, 'Z80 parity input byte')
    for row in parity['results']:
        require(safe(row['fixture']) and '/' not in row['fixture'], 'Z80 fixture path')
        require(row['sourceSha256'] == sha((root / 'plat/z80bench/tests/parity' /
                                          row['fixture']).read_bytes()), 'Z80 fixture hash')
        require(row['ack-8080'] == row['ack-z80'] == 'pass', 'ACK Z80 parity result')
        require(row['sdcc-z80'] == ('pass' if row['fixture'].endswith('.c') else 'skipped'),
                'SDCC parity result')
        expected = (root / 'plat/z80bench/tests/parity' / (row['fixture'] + '.expected')).read_text()
        require(row['traceBytes'] == len(bytes(int(x, 16) for x in expected.split())),
                'Z80 expected trace length')
    (out / 'z80bench-parity-603b3f41.json').write_bytes(parity_raw)
    require(git('rev-parse', 'HEAD') == REVISION and not git('status', '--porcelain'),
            'source changed during verification')
    receipt = {'schemaVersion': 1, 'status': 'passed',
        'sourceRevision': REVISION, 'sourceGitTree': TREE,
        'verifierSha256': sha(Path(__file__).read_bytes()),
        'providerMetadataSha256': sha(metadata_path.read_bytes()),
        'providerArchives': records,
        'linuxPackage': {'archive': linux['artifact'], 'manifestSha256': sha(linux_raw),
            'checksumFileVerified': True, 'installedFileInventory': inventory,
            'installedFileInventoryMatchesQualification': True},
        'windowsPackage': {'archive': windows['artifact'], 'manifestSha256': sha(windows_raw),
            'revision': windows['revision'], 'sourceGitTree': windows['sourceTree'],
            'checksumFileVerified': True, 'installationPerformed': False},
        'relocatedPackageQualification': {'checks': 32, 'successfulLinks': 32,
            'executedOutputChecked': 16, 'stagingHidden': True, 'stagingRestored': True,
            'summarySha256': sha(summary_raw)},
        'z80Parity': {'fixtures': 5, 'ack8080Passes': 5, 'ackZ80Passes': 5,
            'sdccZ80Passes': 2, 'summarySha256': sha(parity_raw)},
        'scope': 'Provider/inner checksums and CRCs, complete Linux installation inventory and embedded provenance, recorded relocation outputs, fixture hashes and Z80 parity outcomes. Native package programs were not re-executed locally; the Windows installer was not installed.'}
    (out / 'native-artifact-verification-603b3f41.json').write_text(json.dumps(receipt, indent=2) + '\n')
    print(json.dumps(receipt, indent=2))


if __name__ == '__main__':
    main()
