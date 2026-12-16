#!/usr/bin/env python3
"""Verify source-bound aslod receipts downloaded from ACK's five-host job."""
import gzip
import hashlib
import json
from pathlib import Path
import zipfile

ROOT = Path(__file__).resolve().parent
EXPECTED_SOURCES = {
    'util/amisc/aslod.c': '3972e5cbe4f317869e4d6ea276736d3ee462041488b4c123f572879fb06f884c',
    'scripts/test-aslod.py': 'ce6baf222a573789d839e6cbceeb6eb8d6a415b332447ef38e2b4832d8080405',
    'h/out.h': 'b7c8f4d2bb2e06298ade356587eab9aa5f6e7b203eeba258b0c5afba3f112168',
}
EXPECTED_HOSTS = {
    'ubuntu-24.04-lp64': ('lp64', True),
    'ubuntu-24.04-wasm32': ('wasm32', True),
    'windows-latest-llp64': ('llp64', False),
    'macos-15-lp64': ('lp64', False),
    'macos-15-intel-lp64': ('lp64', False),
}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def main():
    source = json.loads((ROOT / 'source-metadata.json').read_text())
    artifacts = json.loads((ROOT / 'artifacts.json').read_text())
    jobs = json.loads((ROOT / 'jobs.json').read_text())
    tree = source['head_commit']['tree']
    assert tree == source['merge_checkout']['tree'] == '9834a041f4f6713aec88b85035db3b198db9319f'
    assert source['run']['head_sha'] == source['head_commit']['sha'] == source['pr']['head']
    assert source['merge_checkout']['parents'] == [source['pr']['base'], source['pr']['head']]
    checkout = source['merge_checkout']['sha']
    receipts, rows, hosts = {}, [], set()
    reference = None
    for artifact in artifacts:
        path = ROOT / f"{artifact['id']}.zip"
        if not path.is_file():
            continue
        name = artifact['name']
        assert name.startswith('ack-widths-') and name.endswith('-' + checkout), name
        host = name[len('ack-widths-'):-len(checkout)-1]
        assert host in EXPECTED_HOSTS and host not in hosts, host
        hosts.add(host)
        raw = path.read_bytes()
        actual = sha(raw)
        assert not artifact['expired']
        assert artifact['size_in_bytes'] == len(raw)
        digest = artifact.get('digest')
        if digest:
            assert digest == 'sha256:' + actual, (host, digest, actual)
        with zipfile.ZipFile(path) as archive:
            assert archive.testzip() is None
            names = [p for p in archive.namelist() if p == 'aslod.json' or p.endswith('/aslod.json')]
            assert len(names) == 1, (host, names)
            report_bytes = archive.read(names[0])
            report = json.loads(report_bytes)
        normalized_sources = {key.replace('\\', '/'): value for key, value in report['source_sha256'].items()}
        assert normalized_sources == EXPECTED_SOURCES, (host, normalized_sources)
        assert (report['model'], report['sanitized']) == EXPECTED_HOSTS[host]
        assert report['mode'] == 'component'
        assert report['source_unchanged'] is True and report['converter_unchanged'] is True
        checks = report['checks']
        assert report['count'] == len(checks) == 139
        if reference is None:
            reference = checks
        else:
            assert reference == checks, host
        successful = sum('output_sha256' in result for result in checks.values())
        refused = sum('error' in result for result in checks.values())
        assert successful + refused == 139
        preserving = sum(result.get('output_preserved', False) for result in checks.values())
        absent = sum(result.get('output_absent', False) for result in checks.values())
        assert preserving + absent == refused
        assert absent == 1 and checks['short-section-data']['output_absent'] is True
        receipts[host] = report
        rows.append({'host': host, 'artifact_id': artifact['id'], 'artifact_name': name,
                     'artifact_zip_sha256': actual, 'github_digest_verified': bool(digest),
                     'report_sha256': sha(report_bytes), 'model': report['model'],
                     'sanitized': report['sanitized'], 'checks': 139,
                     'valid_outputs': successful, 'refusals': refused,
                     'preserved_destinations': preserving, 'removed_partial_outputs': absent,
                     'compiler': report.get('compiler'), 'runner': report.get('runner'),
                     'converter_sha256': report['converter_sha256']})
    complete = hosts == set(EXPECTED_HOSTS)
    job_summary = [{key: job.get(key) for key in ('id', 'name', 'status', 'conclusion', 'html_url')}
                   for job in jobs['jobs']]
    if complete:
        assert len(job_summary) == 5
        assert all(job['status'] == 'completed' and job['conclusion'] == 'success' for job in job_summary)
    report_bytes = json.dumps(receipts, indent=2, sort_keys=True).encode() + b'\n'
    compressed = gzip.compress(report_bytes, mtime=0)
    (ROOT / 'aslod-five-hosts-reports.json.gz').write_bytes(compressed)
    summary = {
        'qualification': 'aslod option, flat-image and i51 host-width regression',
        'complete': complete, 'all_downloaded_reports_pass': True,
        'source': source, 'expected_source_sha256': EXPECTED_SOURCES,
        'checkout_note': 'GitHub Actions checked out the synthetic pull-request merge; its complete tree equals the reviewed head tree.',
        'host_count': len(rows), 'case_receipts_equal_across_downloaded_hosts': True,
        'checks_per_host': 139, 'total_host_checks': 139 * len(rows),
        'artifacts': rows, 'jobs': job_summary,
        'reports_gzip_sha256': sha(compressed),
        'scope': 'Actual downloaded five-host component reports; full C/C++ push CI and installed SDK replay are separate gates.',
    }
    (ROOT / 'aslod-five-hosts.json').write_text(json.dumps(summary, indent=2) + '\n')
    print(json.dumps({key: summary[key] for key in ('complete', 'host_count', 'checks_per_host', 'total_host_checks')}))


if __name__ == '__main__':
    main()
