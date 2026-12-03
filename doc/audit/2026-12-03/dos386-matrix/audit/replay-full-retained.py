#!/usr/bin/env python3
"""Replay all required full-artifact checks from selected retained original files.

The original Actions ZIP identity belongs to the independently completed audit.
It is never assigned to the selected archive or a reconstructed container.
Every selected file and every file read by the checks is bound to the complete
original inventory; every original qualification report must be present.
"""
import argparse
import ast
import copy
import gzip
import importlib.util
import json
from pathlib import Path
import re

HERE = Path(__file__).parent


def module(filename, name):
    spec = importlib.util.spec_from_file_location(name, HERE / filename)
    value = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(value)
    return value


audit = module('verify-dos-artifact.py', 'independent_retained_full_core')
retained = module('replay-local-retained.py', 'independent_retained_archive_extraction')
compare = module('compare-delivered-package.py', 'independent_retained_package_comparison')


class OriginalMemberReader:
    def __init__(self, root, inventory):
        self.directory = audit.DirectoryArchive(root)
        self.inventory = inventory
        self.used = set()
        for name in self.directory.namelist():
            audit.require(name in inventory, 'retained member belongs to original artifact: ' + name)
            audit.verify(self.directory.read(name), inventory[name], 'retained/original inventory identity: ' + name)
        original_reports = {name for name in inventory if name.endswith('/qualification.json')}
        retained_reports = {name for name in self.directory.namelist() if name.endswith('/qualification.json')}
        audit.require(original_reports == retained_reports, 'every original qualification report must be retained')

    def namelist(self):
        return self.directory.namelist()

    def getinfo(self, name):
        return self.directory.getinfo(name)

    def read(self, name):
        audit.require(name in self.inventory, 'required member in original full inventory: ' + name)
        data = self.directory.read(name)
        audit.verify(data, self.inventory[name], 'actual required original member: ' + name)
        self.used.add(name)
        return data


def original_metadata(evidence, retention, revision):
    def identified(record):
        audit.safe_path(record['path'])
        data = (evidence / record['path']).read_bytes()
        audit.verify(data, record, 'identified original metadata')
        return data
    original_inventory = retention['originalInventory']
    decoded = gzip.decompress(identified(original_inventory))
    audit.verify(decoded, {'bytes': original_inventory['decodedBytes'], 'sha256': original_inventory['decodedSha256']}, 'original decoded file inventory')
    rows = audit.load_json(decoded)['files']
    audit.require(0 < len(rows) < 100000 and len(rows) == len({row['path'] for row in rows}), 'complete unique original file inventory')
    for row in rows:
        audit.safe_path(row['path'])
        audit.require(type(row['bytes']) is int and row['bytes'] >= 0
                      and re.fullmatch(r'[0-9a-f]{64}', row['sha256']), 'original member identity')
    original_audit_bytes = identified(retention['originalAudit'])
    original = audit.load_json(original_audit_bytes)
    audit.require(original['status'] == 'passed' and original['mode'] == 'full-artifact'
                  and original['source'] == revision, 'independently passed original full-source audit')
    audit.require(original['artifact'] == retention['originalArtifact']
                  and original['workflowRun'] == retention['workflowRun'], 'original Actions identity agreement')
    audit.require(original['verifier'] == audit.identity((HERE / 'verify-dos-artifact.py').read_bytes()), 'same independently controlled core verifier')
    projected = sorted([{key: row[key] for key in ('path', 'bytes', 'sha256')} for row in rows], key=lambda row: row['path'])
    bound_inventory = original['originalFileInventory']
    audit.require(len(projected) == bound_inventory['fileCount']
                  and sum(row['bytes'] for row in projected) == bound_inventory['fileBytes']
                  and audit.digest(audit.canonical(projected)) == bound_inventory['canonicalEntriesSha256'],
                  'complete original inventory independently bound by passed original audit')
    audit.require(original['packageAudit']['status'] == 'passed' and original['packageAudit']['source'] == revision
                  and original['packageAudit']['artifact'] == original['artifact'], 'original complete package audit')
    audit.require(bound_inventory['fileCount'] + bound_inventory['directoryEntries'] == original['packageAudit']['outerZipEntries'],
                  'original inventory covers every original ZIP entry')
    audit.require(sum(row['path'].endswith('/qualification.json') for row in rows)
                  == original['packageAudit']['otherQualificationTopLevelScan']['reports'], 'complete original qualification-report inventory')
    return {row['path']: row for row in rows}, original, {
        'originalArtifact': original['artifact'], 'workflowRun': original['workflowRun'],
        'originalAudit': audit.identity(original_audit_bytes), 'originalInventoryDecoded': audit.identity(decoded),
        'originalFileCount': len(rows), 'originalFileBytes': sum(row['bytes'] for row in rows),
        'canonicalEntriesSha256': bound_inventory['canonicalEntriesSha256']}


def retained_package_audit(reader, repo, revision, output):
    """Use the pinned package/EM audit body with an explicit retained reader.

Only the absent ZIP-container CRC check and its member-count label change.
Every original file read remains mandatory and is independently hash-checked.
The original source text, adapted body and exact adaptation are retained.
"""
    output.mkdir()
    helper_path, prior_adaptation = audit.prepare_base_auditor(repo, revision, output)
    source = helper_path.read_bytes()
    parsed = ast.parse(source)
    main = next(node for node in parsed.body if isinstance(node, ast.FunctionDef) and node.name == 'main')
    contexts = [node for node in main.body if isinstance(node, ast.With)
                and ast.unparse(node.items[0].context_expr) == 'zipfile.ZipFile(io.BytesIO(outer))']
    audit.require(len(contexts) == 1, 'one reviewed outer package-audit body')
    body = copy.deepcopy(contexts[0].body)
    audit.require(ast.unparse(body[0]) == "check(z.testzip() is None, 'outer ZIP CRCs')", 'reviewed outer CRC statement')
    audit.require(ast.unparse(body[1]) == "check(len(z.namelist()) == len(set(z.namelist())), 'duplicate outer ZIP paths')", 'retained duplicate path check')
    audit.require(ast.unparse(body[2]) == "summary['outerZipEntries'] = len(z.namelist())", 'reviewed container-count label')
    body[0] = ast.parse("check(isinstance(z, OriginalMemberReader), 'independently verified original-member reader')").body[0]
    body[2] = ast.parse("summary['retainedReaderEntries'] = len(z.namelist())").body[0]
    function = ast.FunctionDef(name='audit_retained_original_members',
        args=ast.arguments(posonlyargs=[], args=[ast.arg(arg=name) for name in ('z', 'revision', 'summary', 'raw', 'HERE')],
                           kwonlyargs=[], kw_defaults=[], defaults=[]), body=body, decorator_list=[])
    tree = ast.fix_missing_locations(ast.Module(body=[function], type_ignores=[]))
    adapted_source = (ast.unparse(tree) + '\n').encode()
    (output / 'retained-package-audit-body.py').write_bytes(adapted_source)
    helper = audit.module(helper_path, 'retained_source_pinned_package_auditor')
    helper.REPO = repo
    helper.OriginalMemberReader = OriginalMemberReader
    exec(compile(tree, '<source-pinned retained package audit>', 'exec'), helper.__dict__)
    raw = output / 'raw'
    raw.mkdir()
    summary = {'status': 'failed', 'source': revision, 'mode': 'verified-retained-original-members',
               'adapter': {'originalHelper': prior_adaptation,
                           'extractedBody': audit.identity(adapted_source),
                           'changes': ['Replace unavailable outer ZIP CRC check with the verified original-member reader type check.',
                                       'Label the selected retained reader member count distinctly from original ZIP entries.'],
                           'unchanged': 'All package, payload, source, matrix, EM regeneration and qualification-report checks in the original body.'}}
    helper.audit_retained_original_members(reader, revision, summary, raw, output)
    summary['status'] = 'passed'
    summary['limits'] = ['This selected archive is not the original Actions ZIP; original container CRCs are not rerun.',
                         'Every original member used by these checks is required and rehashed against the complete original file inventory.',
                         'Other qualification reports retain the existing top-level-only scan scope.']
    (output / 'summary.json').write_text(json.dumps(summary, indent=2) + '\n')
    return summary


def package_comparison(reader, repo, revision, package_audit, output):
    output.mkdir()
    previous, previous_audit, identity = compare.previous_package(repo, revision)
    current = reader.read('wasm/ack-wasm.zip')
    old, old_raw, old_assets, old_payloads = compare.rehash_package(previous, compare.PREVIOUS_SOURCE, previous_audit['packages']['full'])
    new, new_raw, new_assets, new_payloads = compare.rehash_package(current, revision, package_audit['packages']['full'])
    asset_changes = compare.differences(old_assets, new_assets)
    payload_changes = compare.differences(old_payloads, new_payloads)
    functional = [key for key in sorted((set(old) | set(new)) - {'source', 'native', 'filesystemInventory'}) if old.get(key) != new.get(key)]
    changed = audit.git(repo, 'diff', '--name-only', compare.PREVIOUS_SOURCE, revision).decode().splitlines()
    non_docs = [name for name in changed if not name.startswith('doc/') and name not in ('PLAN.md', 'README.md')]
    audit.require(set(non_docs) == compare.HARNESS_CHANGES, 'reviewed qualification-only source change scope')
    audit.require(not asset_changes and not payload_changes and not functional, 'actual retained full package remains identical beyond provenance')
    (output / 'previous-manifest.json').write_bytes(old_raw)
    (output / 'new-manifest.json').write_bytes(new_raw)
    summary = {'status': 'passed', 'source': revision, 'previousPackage': identity, 'newPackage': audit.identity(current),
               'assets': len(new_assets), 'identicalAssets': len(new_assets), 'payloads': len(new_payloads),
               'identicalPayloads': len(new_payloads), 'identicalNormalizedArchives': sum(name.endswith('.a') for name in new_payloads),
               'sourceManifests': {'previous': {'path': 'previous-manifest.json', **audit.identity(old_raw), 'source': old['source']},
                                   'new': {'path': 'new-manifest.json', **audit.identity(new_raw), 'source': new['source']}},
               'nativeProvenance': {'previous': old['native'], 'new': new['native']},
               'scope': 'Actual old/new assets and decoded normalized payload bytes compared; source and native provenance remain distinct.'}
    (output / 'comparison.json').write_text(json.dumps(summary, indent=2) + '\n')
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', required=True, type=Path)
    parser.add_argument('--revision', default=retained.SOURCE)
    parser.add_argument('--evidence-dir', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    audit.require(re.fullmatch(r'[0-9a-f]{40}', args.revision), 'full expected source revision')
    args.repo, args.evidence_dir, args.output = args.repo.resolve(), args.evidence_dir.resolve(), args.output.resolve()
    audit.require(not args.output.exists(), 'fresh full retained replay output required')
    args.output.mkdir(parents=True)
    result = {'auditStatus': 'failed', 'source': args.revision, 'mode': 'full-retained-files',
              'verifier': audit.identity(Path(__file__).read_bytes()), 'errors': []}
    try:
        metadata = audit.load_json((args.evidence_dir / 'retention.json').read_bytes())
        original_inventory, original_audit, result['originalIdentity'] = original_metadata(args.evidence_dir, metadata, args.revision)
        extracted, result['retention'] = retained.extract(args.evidence_dir, args.output, args.revision)
        reader = OriginalMemberReader(extracted, original_inventory)
        expected = audit.source_expectations(args.repo, args.revision, audit.DEFAULT_BASELINE)
        sources = {path: audit.source_file(args.repo, args.revision, path) for path in audit.SOURCE_PATHS}
        tree = audit.git(args.repo, 'rev-parse', args.revision + '^{tree}').decode().strip()
        manifest_bytes = audit.read(reader, 'wasm/package/manifest.json')
        audit.verify(manifest_bytes, original_audit['packageAudit']['packages']['full']['manifest'], 'retained originally audited manifest')
        manifest = audit.load_json(manifest_bytes)
        provisioning = audit.read(reader, 'wasm/dos-test-deps/provisioning.json')
        matrices, native_reference = [], None
        for browser, hosts in [('chromium', ['node', 'chromium']), ('firefox', ['firefox']), ('webkit', ['webkit'])]:
            prefix = 'wasm/targets/' + browser
            report = audit.load_json(audit.read(reader, prefix + '/qualification.json'))
            matrix = audit.audit_matrix(reader, prefix, report, expected, sources, args.revision, tree,
                                        provisioning, list(expected['targets']), hosts, manifest, audit.identity(manifest_bytes))
            native = matrix.pop('nativeDosBytes')
            audit.require(native_reference is None or native_reference == native, 'identical repeated native DOS matrix artifacts')
            native_reference = native
            matrices.append(matrix)
        result['matrices'] = matrices
        result['dosExecutionObservations'] = sum(len(rows) for matrix in matrices for rows in matrix['groups'].values())
        audit.require(result['dosExecutionObservations'] == original_audit['dosExecutionObservations'] == 364, 'all seven full-matrix DOS observations')
        real = module('audit-real-controls.py', 'retained_real_controls')
        result['realControls'] = real.audit_controls(reader, 'wasm/dos-execution-controls', sources, args.revision, tree, provisioning, manifest['native'])
        occam = module('audit-occam-evidence.py', 'retained_occam_gate')
        result['separateOccamEvidence'] = occam.audit_occam(reader, 'wasm/occam-dos', args.repo, args.revision, provisioning,
                                                         manifest['native'], report['nativeToolchain']['files'], 'passed')
        result['packageAudit'] = retained_package_audit(reader, args.repo, args.revision, args.output / 'package-audit')
        for field in ('packages', 'emRegeneration', 'otherQualificationTopLevelScan'):
            audit.require(result['packageAudit'][field] == original_audit['packageAudit'][field], 'retained/original package audit agreement: ' + field)
        mips = module('audit-isolated-mips.py', 'retained_isolated_mips_membership')
        result['isolatedMipsMembership'] = mips.audit_mips(reader, args.repo, args.revision, expected, result['packageAudit']['packages']['mips'])
        result['deliveredPackageComparison'] = package_comparison(reader, args.repo, args.revision, result['packageAudit'], args.output / 'package-comparison')
        used = [original_inventory[name] for name in sorted(reader.used)]
        used_bytes = (json.dumps({'files': used}, indent=2) + '\n').encode()
        (args.output / 'required-original-members.json').write_bytes(used_bytes)
        result['requiredOriginalMembers'] = {'path': 'required-original-members.json', **audit.identity(used_bytes),
                                            'files': len(used), 'fileBytes': sum(row['bytes'] for row in used)}
        result['auditStatus'] = 'passed'
        result['limits'] = ['Selected retained files are bound to the complete original inventory and the independently passed original audit.',
                            'Original Actions ZIP identity is recorded separately; this replay does not reconstruct or rehash that absent ZIP container.',
                            'Every original file read by these checks is mandatory; every original qualification report is retained.',
                            'No new compiler, browser or DOS execution; original file bytes, source expectations and package/EM relationships are rechecked.',
                            'Other target execution receipts and other qualification reports preserve their original narrower audit scope.']
    except Exception as error:
        result['errors'].append(str(error))
    (args.output / 'summary.json').write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps({key: result.get(key) for key in ('auditStatus', 'source', 'mode', 'dosExecutionObservations', 'requiredOriginalMembers', 'errors')}, indent=2))
    return 0 if result['auditStatus'] == 'passed' else 1


if __name__ == '__main__':
    raise SystemExit(main())
