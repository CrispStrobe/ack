#!/usr/bin/env python3
"""Construct an explicitly unbuilt test overlay; never a release package."""
import argparse
import copy
import hashlib
import importlib.util
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import stat
import subprocess
import sys
import zipfile

BASE = '2bb507e47fb596ac3484b3312cafc6d5ddc727f9'
BASE_MAIN = 'b98cfcae083977f92fdeff0f493d6de2cf898d13'
INCOMING = '649ced4135eb152b899a38c39b55dff2416b86af'
ARCHIVE_BYTES = 13733233
ARCHIVE_SHA256 = '3ddbe7bd6b8f9397b796b82f5764df6e4c02f751091bb7083431a6782ac6bd53'
MANIFEST_SHA256 = 'a08b0f8927b2b0b4ede010e32f389e392f8811867d42e12475bbe625ac13f0e7'
ENCODER = '/ack/lib/ack/em_encode'
EXPECTED_INCOMING = {
    '.github/workflows/ccpp.yml', 'README.md', 'doc/EXTERNAL-EM.md',
    'scripts/dos_execution.py', 'scripts/external-em.py',
    'tests/external-em/check.py', 'tests/wasm/dos-execution.py',
    'scripts/build-wasm.py', 'tests/wasm/external-em-requests.mjs',
    'tests/wasm/external-em.mjs', 'wasm/ack.mjs',
}
COMPILED_ROOTS = {'first', 'lang', 'lib', 'mach', 'modules', 'plat', 'util', 'h', 'em'}
COMPILED_FILES = {'build.py', 'Makefile', 'config.mk'}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def require(value, message):
    if not value:
        raise ValueError(message)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--package-zip', type=Path, required=True)
    parser.add_argument('--repo', type=Path, required=True)
    parser.add_argument('--output-root', type=Path, required=True)
    args = parser.parse_args()
    out = args.output_root.resolve()
    out.mkdir(parents=True, exist_ok=True)
    package = out / 'overlay-package'
    require(not package.exists(), 'overlay destination already exists; refusing to overwrite it')

    def git(*argv):
        return subprocess.check_output(['git', '-C', str(args.repo), *argv])

    def source(revision, path):
        return git('show', revision + ':' + path)

    changed = set(git('diff', '--name-only', BASE_MAIN, INCOMING).decode().splitlines())
    require(changed == EXPECTED_INCOMING, 'incoming source delta exceeds reviewed #145/#147 files')
    difference = git('diff', '--name-only', BASE, INCOMING).decode().splitlines()
    compiler_differences = [p for p in difference
                           if p.split('/')[0] in COMPILED_ROOTS or p in COMPILED_FILES]
    compiler_rows = []
    for path in compiler_differences:
        # These are the already-qualified W64 edits in BASE, absent from main.
        require(git('rev-parse', BASE_MAIN + ':' + path) == git('rev-parse', INCOMING + ':' + path),
                'incoming main changes a compiled input: ' + path)
        compiler_rows.append({'path': path,
                              'qualifiedBaseBlob': git('rev-parse', BASE + ':' + path).decode().strip(),
                              'incomingAndBaselineBlob': git('rev-parse', INCOMING + ':' + path).decode().strip()})

    api = (args.repo / 'wasm/ack.mjs').read_bytes()
    builder_bytes = (args.repo / 'scripts/build-wasm.py').read_bytes()
    old_builder = source(BASE, 'scripts/build-wasm.py')
    old_models = b'"em22": (2, 2, ("em22", "cpm", "pc86")),'
    new_models = b'"em22": (2, 2, ("em22", "cpm", "pc86", "msdos86")),'
    require(old_builder.count(old_models) == 1 and
            old_builder.replace(old_models, new_models) == builder_bytes,
            'builder changed beyond the reviewed external-EM allowlist')
    require(api == source(INCOMING, 'wasm/ack.mjs'), 'worktree public API differs from #147')
    require((args.repo / 'wasm/runtime.mjs').read_bytes() == source(BASE, 'wasm/runtime.mjs'),
            'SC01 runtime changed from the qualified base')

    sys.dont_write_bytecode = True
    sys.path.insert(0, str(args.repo / 'scripts'))
    spec = importlib.util.spec_from_file_location('overlay_builder', args.repo / 'scripts/build-wasm.py')
    builder = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(builder)
    for path in builder.WEB_ASSETS.values():
        if path != 'wasm/ack.mjs':
            require((args.repo / path).read_bytes() == source(BASE, path),
                    'another hosted input differs from qualified base: ' + path)

    archive_bytes = args.package_zip.read_bytes()
    require(len(archive_bytes) == ARCHIVE_BYTES and sha(archive_bytes) == ARCHIVE_SHA256,
            'nested archive identity differs from the verified CI package')
    with zipfile.ZipFile(args.package_zip) as archive:
        entries = [e for e in archive.infolist() if not e.is_dir()]
        require(len(entries) == len({e.filename for e in entries}), 'duplicate ZIP members')
        for entry in entries:
            path = PurePosixPath(entry.filename)
            require(not path.is_absolute() and '..' not in path.parts and
                    not stat.S_ISLNK(entry.external_attr >> 16), 'unsafe package member')
        original_bytes = archive.read('manifest.json')
        require(sha(original_bytes) == MANIFEST_SHA256, 'base manifest identity differs')
        original = json.loads(original_bytes)
        require(original['source']['revision'] == BASE and original['source']['dirty'] is False,
                'base package source is not the verified clean checkpoint')
        inventory = {row['path']: row for row in original['files']}
        require(len(inventory) == len(original['files']) == 150, 'unexpected payload inventory')
        require({e.filename for e in entries} == set(inventory) | {'manifest.json'},
                'archive membership differs from base manifest')
        needed = sum(e.file_size for e in entries)
        space = shutil.disk_usage(out).free
        require(space >= needed + 12 * 1024 * 1024,
                f'insufficient disk space: {space} free, {needed} package plus 12 MiB reserve required')
        (out / 'original-2bb507e4-manifest.json').write_bytes(original_bytes)
        package.mkdir()
        for entry in entries:
            data = archive.read(entry.filename)
            if entry.filename != 'manifest.json':
                row = inventory[entry.filename]
                require(len(data) == row['bytes'] and sha(data) == row['sha256'],
                        'base payload bytes differ: ' + entry.filename)
            destination = package / entry.filename
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(data)

    manifest = copy.deepcopy(original)
    caps = manifest['capabilities']
    require(ENCODER in manifest['stages'], 'base package lacks the encoder stage')
    detail = caps['targetDetails']['msdos86']
    require(ENCODER not in detail['stages'], 'base already advertises the new DOS86 encoder route')
    require(detail['dataModel']['em'] == {'wordBytes': 2, 'pointerBytes': 2}, 'DOS86 layout differs')
    detail['stages'].append(ENCODER)
    caps['externalEm'] = builder.external_em_capability(caps['targets'])
    require(caps['externalEm']['models']['em22']['targets'] == ['em22', 'cpm', 'pc86', 'msdos86'],
            'builder did not derive the reviewed EM22 routes')
    (package / 'ack.mjs').write_bytes(api)
    for row in manifest['files']:
        if row['path'] == 'ack.mjs':
            row.update(bytes=len(api), sha256=sha(api))
    del manifest['source']
    manifest['testOverlay'] = {
        'kind': 'local-composition-test-overlay',
        'notACleanBuildOrRelease': True,
        'baseSourceRevision': BASE,
        'baseManifestSha256': sha(original_bytes),
        'baseArchiveSha256': ARCHIVE_SHA256,
        'apiSourceRevision': INCOMING,
        'apiSha256': sha(api),
        'capabilityBuilderSha256': sha(builder_bytes),
        'changes': ['ack.mjs', 'externalEm declaration', 'msdos86 encoder stage',
                    'ack.mjs inventory identity', 'remove top-level clean source claim'],
    }
    final_manifest = (json.dumps(manifest, indent=2, sort_keys=True) + '\n').encode()
    (package / 'manifest.json').write_bytes(final_manifest)
    unchanged = []
    for row in manifest['files']:
        data = (package / row['path']).read_bytes()
        require(len(data) == row['bytes'] and sha(data) == row['sha256'], 'overlay payload mismatch')
        if row['path'] != 'ack.mjs':
            require(row == inventory[row['path']], 'unchanged inventory entry was altered')
            unchanged.append(row['path'])
    require(len(unchanged) == 149, 'unexpected unchanged payload count')
    require((package / 'runtime.mjs').read_bytes() == source(BASE, 'wasm/runtime.mjs'),
            'packaged SC01 runtime differs from qualified base')
    report = {
        'schemaVersion': 1, 'status': 'constructed-and-verified',
        'scope': 'TEST OVERLAY ONLY: no clean rebuild, new package source-tree hash, or release claim',
        'package': str(package), 'baseSource': original['source'],
        'baseArchive': {'bytes': ARCHIVE_BYTES, 'sha256': ARCHIVE_SHA256},
        'baseManifestSha256': sha(original_bytes), 'overlayManifestSha256': sha(final_manifest),
        'archiveMembers': 151, 'payloadFiles': 150, 'extractedBytes': needed,
        'unchangedPayloadCount': 149, 'unchangedPayloadPaths': unchanged,
        'changedPayload': {'path': 'ack.mjs', 'baseSha256': inventory['ack.mjs']['sha256'],
                           'overlaySha256': sha(api), 'bytes': len(api)},
        'externalEm': caps['externalEm'], 'testOverlay': manifest['testOverlay'],
        'sourceComparison': {
            'baselineMain': BASE_MAIN, 'qualifiedBase': BASE, 'incomingMain': INCOMING,
            'allIncomingChangedPaths': sorted(changed),
            'compiledNamespaceRoots': sorted(COMPILED_ROOTS),
            'compiledRootFiles': sorted(COMPILED_FILES),
            'qualifiedW64DifferencesAlreadyInBase': compiler_rows,
            'newCompiledNamespaceChangesFromIncoming': [],
            'otherHostedAssetSourcesMatchQualifiedBase': True,
            'buildRecipeDifference': 'Only EXTERNAL_EM_MODELS adds msdos86',
        },
        'worktreeHead': git('rev-parse', 'HEAD').decode().strip(),
        'constructorSha256': sha(Path(__file__).read_bytes()),
    }
    (out / 'overlay-construction.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps({key: report[key] for key in ('status', 'archiveMembers', 'payloadFiles',
                                                  'unchangedPayloadCount', 'overlayManifestSha256')}))


if __name__ == '__main__':
    main()
