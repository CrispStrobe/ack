def audit_retained_original_members(z, revision, summary, raw, HERE):
    check(isinstance(z, OriginalMemberReader), 'independently verified original-member reader')
    check(len(z.namelist()) == len(set(z.namelist())), 'duplicate outer ZIP paths')
    summary['retainedReaderEntries'] = len(z.namelist())
    packages = {}
    payloads = {}
    package_bytes = {}
    for label, prefix in [('full', 'wasm'), ('mips', 'wasm-mips-only/.obj/wasm')]:
        receipt = json.loads(z.read(prefix + '/build-receipt.json'))
        data = z.read(prefix + '/ack-wasm.zip')
        verify(data, receipt['archive'], label + ' ZIP receipt')
        with zipfile.ZipFile(io.BytesIO(data)) as package:
            check(package.testzip() is None, label + ' nested ZIP CRCs')
            manifest_data = package.read('manifest.json')
            manifest = json.loads(manifest_data)
            check(sha(manifest_data) == receipt['manifestSha256'], label + ' manifest identity')
            check(manifest_data == z.read(prefix + '/package/manifest.json'), label + ' retained manifest')
            check(manifest['source'] == receipt['source'], label + ' receipt source')
            check(manifest['source']['revision'] == revision and manifest['source']['dirty'] is False and (not manifest['source']['changedPaths']), label + ' clean source identity')
            check(set(package.namelist()) == {'manifest.json'} | {x['path'] for x in manifest['files']}, label + ' package membership')
            retained = {}
            for entry in manifest['files']:
                path = entry['path']
                contents = package.read(path)
                verify(contents, entry, label + '/' + path)
                check(contents == z.read(prefix + '/package/' + path), label + ' retained package/' + path)
                retained[path] = contents
            filesystem = json.loads(retained[manifest['filesystem']])
            inv = {x['path']: x for x in manifest['filesystemInventory']}
            check(len(inv) == manifest['filesystemFileCount'] == len(filesystem['files']), label + ' payload count')
            decoded = {}
            archives = []
            for entry in filesystem['files']:
                path = entry['path']
                check(path not in decoded, label + ' duplicate filesystem path')
                contents = base64.b64decode(entry['data'], validate=True)
                verify(contents, inv[path], label + ' payload ' + path)
                decoded[path] = contents
                if path.endswith('.a'):
                    members = archive_members(contents, canonical=True)
                    archives.append({'path': path, 'members': len(members), **record(contents)})
            packages[label] = {'archive': record(data), 'manifest': record(manifest_data), 'files': len(package.namelist()), 'payloads': len(decoded), 'archives': len(archives), 'wasmModules': sum((p.endswith('.wasm') for p in retained)), 'source': manifest['source']}
            payloads[label] = decoded
            package_bytes[label] = retained
            gzip.open(raw / (label + '-manifest.json.gz'), 'wb').write(manifest_data)
            gzip.open(raw / (label + '-build-receipt.json.gz'), 'wb').write(z.read(prefix + '/build-receipt.json'))
            (raw / (label + '-archives.json')).write_text(json.dumps(archives, indent=2) + '\n')
            if label == 'full':
                destination = HERE / 'package'
                destination.mkdir(exist_ok=True)
                for member in package.namelist():
                    check('/' not in member and member not in ('.', '..'), 'flat package extraction')
                    (destination / member).write_bytes(package.read(member))
                source, git_blobs = source_inventory(manifest['sourceExcludedPaths'], revision)
                check(source['files'] == manifest['source']['sourceFileCount'] and source['sha256'] == manifest['source']['sourceTreeSha256'], 'independent Git source inventory')
                summary['sourceInventory'] = source
    summary['packages'] = packages
    check(z.read('wasm/ack-wasm-cpm.zip') == z.read('wasm/ack-wasm.zip'), 'legacy package alias identity')
    common_payloads = sorted(set(payloads['full']) & set(payloads['mips']))
    different_payloads = [p for p in common_payloads if payloads['full'][p] != payloads['mips'][p]]
    common_modules = sorted((p for p in set(package_bytes['full']) & set(package_bytes['mips']) if p.endswith('.wasm')))
    different_modules = [p for p in common_modules if package_bytes['full'][p] != package_bytes['mips'][p]]
    summary['independentFullAndMipsBuilds'] = {'commonPayloads': len(common_payloads), 'commonArchives': sum((p.endswith('.a') for p in common_payloads)), 'differentPayloads': different_payloads, 'commonWasmModules': len(common_modules), 'differentWasmModules': different_modules, 'scope': 'Independent full and isolated MIPS builds within one Linux CI job; not cross-host/full-package reproducibility'}
    matrices = []
    for path in ['wasm/targets/' + host + '/qualification.json' for host in ('chromium', 'firefox', 'webkit')] + ['wasm-mips-only/.obj/wasm/targets-node/qualification.json']:
        d = json.loads(z.read(path))
        check(d['status'] == 'passed' and d['compilerSource']['revision'] == revision and (not d['compilerSource']['dirty']), 'matrix source/status')
        root = path.rsplit('/', 1)[0] + '/'
        cells = {}
        count = 0

        def key(cell):
            return (cell['target'], cell['id'], cell['optimize'])

        def artifact(cell):
            data = z.read(root + cell['artifact']['path'])
            verify(data, cell['artifact'], 'matrix artifact')
            return data

        def execution(cell):
            ex = cell.get('execution', {})
            if ex.get('status') == 'passed':
                check(ex['normalizedOutput'] == ex['expectedOutput'] and (not ex['timedOut']), 'matrix execution output/timeout expectations')
                if ex['expectedExitCode'] is not None:
                    check(ex['exitCode'] == ex['expectedExitCode'], 'matrix guest exit expectation')
                else:
                    check(ex.get('runner') == 'pc86-bios' and ex.get('guestExitStatusAvailable') is False, 'unavailable guest exit contract')
                    boot = ex['bootObservation']
                    check(boot['reachedBootTerminalLoop'] and boot['stoppedAfterBootLoop'] and (not boot['timedOut']) and (boot['exitCode'] == ex['exitCode']), 'bounded PC boot terminal loop')
            else:
                check(ex.get('status') == 'not-run', 'unexpected matrix execution status')
        for cell in d['nativeCells']:
            check(cell['compile']['status'] == 'passed' and cell['compile']['exitCode'] == 0 and (not cell['compile']['timedOut']), 'native compile status')
            cells[key(cell)] = artifact(cell)
            execution(cell)
        for host, result in d['engines'].items():
            check(result['status'] == 'passed' and len(result['cells']) == len(cells), 'host matrix completeness')
            for cell in result['cells']:
                check(cell['status'] == 'passed' and all((s['exitCode'] == 0 for s in cell['stages'])), 'host compile status')
                check(artifact(cell) == cells[key(cell)], 'actual native/hosted bytes')
                execution(cell)
                count += 1
        matrices.append({'report': path, 'nativeArtifacts': len(cells), 'hostedArtifactsAndDirectComparisons': count, 'summary': d['summary']})
        gzip.open(raw / path.replace('/', '__').replace('.json', '.json.gz'), 'wb').write(z.read(path))
    summary['matrices'] = matrices
    rebuild_root = 'wasm/em-library-reproducibility/rebuild/'
    rebuild = json.loads(z.read(rebuild_root + 'summary.json'))
    plan = json.loads(z.read(rebuild_root + 'plan.json'))
    check(rebuild['status'] == 'passed' and rebuild['source']['revision'] == revision and (not rebuild['errors']), 'regeneration status/source')

    def tar_payloads(name):
        data = z.read(rebuild_root + name)
        with tarfile.open(fileobj=io.BytesIO(data), mode='r:gz') as archive:
            members = archive.getmembers()
            check(all((m.isfile() for m in members)), 'non-file tar member')
            check(len(members) == len({m.name for m in members}), 'duplicate tar member')
            return {m.name: archive.extractfile(m).read() for m in members}
    before = tar_payloads('baseline/native-members-and-archives.tar.gz')
    after = tar_payloads('outputs-after-attempt.tar.gz')
    rebuilt = tar_payloads('rebuilt-archives.tar.gz')
    for path in plan['members']:
        check(before[path] == after[path], 'actual regenerated member bytes: ' + path)
    for row in plan['archives']:
        path = row['raw']
        check(after[path] == after[row['staged']] == rebuilt[path], 'raw/staged/rebuilt archive identity')
        check(normalize(before[path]) == normalize(after[path]) == payloads['full'][row['virtual']], 'normalized archive/package identity')
        actual_members = archive_members(after[path])
        expected_members = [(PurePosixPath(p).name.encode()[:14].ljust(14, b'\x00'), after[p]) for p in row['members']]
        check(actual_members == expected_members, 'archive ordered member names and payloads')
    for command in rebuild['commands']:
        verify(z.read(rebuild_root + command['log']), command['output'], 'regeneration command log')
        check(command['exitCode'] == 0 and (not command['timedOut']), 'regeneration command success')
    recipe_pattern = re.compile('^\\[\\d+/\\d+\\] sh (.+)$', re.M)
    for filename in ('rebuild-preview.log', 'rebuild.log'):
        recipes = recipe_pattern.findall(z.read(rebuild_root + filename).decode())
        check(len(recipes) == len(plan['recipes']) and set(recipes) == set(plan['recipes']), 'actual recipe set ' + filename)
    summary['emRegeneration'] = {'members': len(plan['members']), 'archives': len(plan['archives']), 'recipesScheduledAndExecuted': len(plan['recipes']), 'rawArchiveChanges': sum((before[r['raw']] != after[r['raw']] for r in plan['archives'])), 'orderedMemberPayloadsAndZeroPadding': 'passed', 'normalizedPackageIdentity': 'passed'}
    gzip.open(raw / 'em-regeneration-summary.json.gz', 'wb').write(z.read(rebuild_root + 'summary.json'))
    statuses = []
    for name in z.namelist():
        if name.endswith('/qualification.json'):
            data = json.loads(z.read(name))
            status = data.get('status')
            passed = data.get('passed')
            check(status in (None, 'passed'), 'qualification status ' + name)
            check(passed in (None, True), 'qualification passed field ' + name)
            statuses.append({'path': name, 'status': status, 'passed': passed})
    summary['otherQualificationTopLevelScan'] = {'reports': len(statuses), 'explicitStatusPassed': sum((x['status'] == 'passed' for x in statuses)), 'explicitBooleanPassed': sum((x['passed'] is True for x in statuses)), 'missingTopLevelStatus': sum((x['status'] is None and x['passed'] is None for x in statuses))}
    (raw / 'qualification-statuses.json').write_text(json.dumps(statuses, indent=2) + '\n')
