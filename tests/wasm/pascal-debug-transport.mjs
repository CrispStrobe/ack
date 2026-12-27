import assert from 'node:assert/strict';
import {execFileSync, spawnSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {mkdir, mkdtemp, readFile, rm, writeFile} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {dirname, join, resolve, sep} from 'node:path';
import {pathToFileURL} from 'node:url';

const [packageDir, sdkDir, receipt] = process.argv.slice(2);
assert.ok(packageDir && sdkDir, 'Usage: node tests/wasm/pascal-debug-transport.mjs PACKAGE NATIVE_ACKDIR [RECEIPT.json]');
const baseURL = pathToFileURL(resolve(packageDir) + sep);
const {createCompiler} = await import(new URL('ack.mjs', baseURL));
const {createEmRunner} = await import(new URL('em.mjs', baseURL));
const {makePascalDebugMap, openPascalDebugReplay} = await import(new URL('pascal-debug-map.mjs', baseURL));
const compiler = createCompiler({baseURL});
const runner = createEmRunner({baseURL});
const cwd = await mkdtemp(join(tmpdir(), 'ack-pascal-debug-transport-'));
const sha = bytes => createHash('sha256').update(bytes).digest('hex');
try {
    const source = 'nested/ownership.p';
    const files = {
        [source]: await readFile(new URL('pascal/ownership.p', import.meta.url), 'utf8'),
        'nested/print.p.inc': await readFile(new URL('pascal/print.p.inc', import.meta.url), 'utf8'),
        'provider/unused.c': 'int provider_unused(void) { return 64; }\n'
    };
    const request = {language: 'pascal', target: 'em44', lineNumbers: true, optimize: 0,
        entrypoints: [source], output: 'ownership.out', files, pascalProvider: {
            schemaVersion: 1, id: 'pascal-debug-transport', model: 'em44', sources: ['provider/unused.c']
        }};
    for (const [file, contents] of Object.entries(files)) {
        const path = join(cwd, file);
        await mkdir(dirname(path), {recursive: true});
        await writeFile(path, contents);
    }
    const native = resolve(sdkDir, 'bin/ack');
    const nativeOptions = {cwd, env: {...process.env, ACKDIR: resolve(sdkDir)}, timeout: 30000};
    execFileSync(native, ['-mem44', '-O0', '-NL', '-g', '-c.k', '-o', 'ownership.k', source], nativeOptions);
    const nativeCompact = await readFile(join(cwd, 'ownership.k'));
    const ordinary = await compiler.compile(request);
    assert.equal(Object.hasOwn(ordinary, 'debugSymbols'), false);
    assert.equal(ordinary.stages.some(stage => stage.args.includes('-g') || stage.args.includes('-p')), false);
    const enabled = {...request, debugSymbols: true};
    const qualified = await compiler.compile(enabled);
    const {artifact, debugSymbols} = qualified;
    assert.deepEqual(artifact, ordinary.artifact);
    assert.equal(qualified.stdout, '');
    assert.equal(debugSymbols.schemaVersion, 1);
    assert.equal(debugSymbols.imageSha256, sha(artifact));
    assert.equal(debugSymbols.source, source);
    assert.deepEqual(Buffer.from(debugSymbols.compactEm), nativeCompact);
    assert.equal(debugSymbols.compactEmSha256, sha(nativeCompact));
    assert.deepEqual(qualified.stages.filter(stage => stage.args.includes('-g') || stage.args.includes('-p'))
        .map(stage => stage.program), ['/ack/lib/ack/em_pc', '/ack/lib/ack/em_ass']);
    assert.equal(debugSymbols.procedures.some(procedure => procedure.emName === 'provider_unused'), false);

    const scopes = debugSymbols.procedures.filter(procedure => /^_\d+inspect$/.test(procedure.emName));
    assert.equal(scopes.length, 2);
    const shared = {file: 'nested/print.p.inc', line: 1};
    const initial = {file: source, line: 6};
    const map = await makePascalDebugMap(enabled, artifact, {shared, initial});
    const session = {runner, request: enabled, artifact, map, debugSymbols, instructionLimit: 100000};
    const replay = await openPascalDebugReplay(session);
    const entry = await replay.run({breakpoints: [initial]});
    assert.deepEqual(await replay.readLocal(entry.lineStop, 'x'), {name: 'x', type: 'int32', value: null});
    await assert.rejects(replay.readLocal({...entry.lineStop}, 'x'), {code: 'INVALID_DEBUG_STOP'});
    let after = 0;
    let frame;
    for (const [index, offset, value] of [[0, -4, 11], [1, -8, 22]]) {
        const {lineStop, exitCode} = await replay.run({after, breakpoints: [shared]});
        assert.equal(exitCode, null);
        const scope = debugSymbols.procedures.find(({startPC, endPC}) => startPC <= lineStop.nextPC && lineStop.nextPC < endPC);
        assert.deepEqual(scope, scopes[index]);
        assert.equal(scope.frameBytes, -offset);
        assert.deepEqual(await replay.readLocal(lineStop, 'X'), {name: 'x', type: 'int32', value});
        if (index === 0) {
            await assert.rejects(replay.readLocal(lineStop, 'other'), {code: 'UNKNOWN_DEBUG_LOCAL'});
        } else {
            assert.deepEqual(await replay.readLocal(lineStop, 'other'), {name: 'other', type: 'int32', value: 17});
        }
        assert.equal(lineStop.frame, frame ?? lineStop.frame);
        frame = lineStop.frame;
        after = lineStop.events;
    }
    const changedCompact = Uint8Array.from(debugSymbols.compactEm);
    changedCompact[changedCompact.length - 1] ^= 1;
    await assert.rejects(openPascalDebugReplay({...session,
        debugSymbols: {...debugSymbols, compactEm: changedCompact}}), {code: 'STALE_DEBUG_SYMBOLS'});
    const wrongRanges = structuredClone(debugSymbols);
    wrongRanges.procedures[0].startPC++;
    await assert.rejects(openPascalDebugReplay({...session, debugSymbols: wrongRanges}), {code: 'INVALID_DEBUG_SYMBOLS'});
    const cancelled = new AbortController();
    cancelled.abort();
    await assert.rejects(replay.readLocal(entry.lineStop, 'x', {signal: cancelled.signal}), {code: 'ABORTED'});

    const signedRequest = {...enabled, pascalProvider: undefined, entrypoints: ['signed.p'], files: {
        'signed.p': [
            'program signed(output);', 'procedure inspect;', 'var number: integer;', 'begin',
            '  number := -7;', '  writeln(number:1)', 'end;', 'begin', '  inspect', 'end.'
        ].join('\n') + '\n'
    }};
    const signed = await compiler.compile(signedRequest);
    const negative = {file: 'signed.p', line: 6};
    const signedMap = await makePascalDebugMap(signedRequest, signed.artifact, {negative});
    const signedReplay = await openPascalDebugReplay({...session, request: signedRequest, artifact: signed.artifact,
        map: signedMap, debugSymbols: signed.debugSymbols});
    const signedStop = await signedReplay.run({breakpoints: [negative]});
    assert.deepEqual(await signedReplay.readLocal(signedStop.lineStop, 'number'), {name: 'number', type: 'int32', value: -7});

    for (const target of ['em44', 'em22']) {
        const scalarFile = 'scalars.p';
        const scalarRequest = {...enabled, target, pascalProvider: undefined, entrypoints: [scalarFile], files: {
            [scalarFile]: await readFile(new URL('pascal/scalars.p', import.meta.url), 'utf8')
        }};
        const scalars = await compiler.compile(scalarRequest);
        const scalarSpans = {
            initial: {file: scalarFile, line: 11}, assigned: {file: scalarFile, line: 15},
            reset: {file: scalarFile, line: 18}, invalid: {file: scalarFile, line: 21}
        };
        const scalarMap = await makePascalDebugMap(scalarRequest, scalars.artifact, scalarSpans);
        const scalarReplay = await openPascalDebugReplay({...session, request: scalarRequest, artifact: scalars.artifact,
            map: scalarMap, debugSymbols: scalars.debugSymbols});
        const scalarEntry = await scalarReplay.run({breakpoints: [scalarSpans.initial]});
        assert.deepEqual(await scalarReplay.readLocal(scalarEntry.lineStop, 'ready'), {name: 'ready', type: 'boolean', value: null});
        assert.deepEqual(await scalarReplay.readLocal(scalarEntry.lineStop, 'letter'), {name: 'letter', type: 'char', value: null});
        const assigned = await scalarReplay.run({breakpoints: [scalarSpans.assigned]});
        assert.deepEqual(await scalarReplay.readLocal(assigned.lineStop, 'ready'), {name: 'ready', type: 'boolean', value: true});
        assert.deepEqual(await scalarReplay.readLocal(assigned.lineStop, 'letter'), {name: 'letter', type: 'char', value: 'é'});
        assert.deepEqual(await scalarReplay.readLocal(assigned.lineStop, 'number'), {name: 'number', type: target === 'em22' ? 'int16' : 'int32', value: -17});
        await assert.rejects(scalarReplay.readLocal(assigned.lineStop, 'count'), {code: 'UNKNOWN_DEBUG_LOCAL'});
        const reset = await scalarReplay.run({breakpoints: [scalarSpans.reset]});
        assert.deepEqual(await scalarReplay.readLocal(reset.lineStop, 'ready'), {name: 'ready', type: 'boolean', value: false});
        assert.deepEqual(await scalarReplay.readLocal(reset.lineStop, 'letter'), {name: 'letter', type: 'char', value: '\0'});
        const invalid = await scalarReplay.run({breakpoints: [scalarSpans.invalid]});
        await assert.rejects(scalarReplay.readLocal(invalid.lineStop, 'ready'), {code: 'INVALID_DEBUG_LOCAL_VALUE'});
        await assert.rejects(scalarReplay.readLocal(invalid.lineStop, 'letter'), {code: 'INVALID_DEBUG_LOCAL_VALUE'});
    }

    const em44 = await qualifyParameters('em44', native, nativeOptions);
    const em22 = await qualifyParameters('em22', native, nativeOptions);

    for (const options of [{optimize: 1}, {lineNumbers: false},
        {target: 'cpm', pascalProvider: undefined}, {debugSymbols: 'yes'}]) {
        await assert.rejects(compiler.compile({...enabled, ...options}, {timeoutMs: 1}), {code: 'UNSUPPORTED_OPTION'});
    }
    await assert.rejects(compiler.compile({...enabled, files: {...files, 'ownership.k': 'auxiliary file'}},
        {timeoutMs: 1}), {code: 'INVALID_REQUEST'});
    if (receipt) {
        const manifest = await readFile(new URL('manifest.json', baseURL));
        const {source: packageSource, files: packageFiles, stages} = JSON.parse(manifest);
        const interpreter = stages['/ack/lib/ack/em_int'];
        const assetNames = ['pascal-debug-map.mjs', 'runtime.mjs', 'em.mjs', 'em-runtime.mjs',
            interpreter.module, interpreter.wasm];
        const assets = {};
        for (const name of assetNames) {
            const bytes = await readFile(new URL(name, baseURL));
            const entry = {path: name, bytes: bytes.length, sha256: sha(bytes)};
            assert.deepEqual(packageFiles.find(file => file.path === name), entry);
            assets[name] = entry.sha256;
        }
        const nativeRunnerSha256 = sha(await readFile(resolve(sdkDir, 'lib/ack/em_int')));
        await writeFile(receipt, JSON.stringify({schemaVersion: 1, packageSource,
            manifestSha256: sha(manifest), assets, nativeRunnerSha256, ...em44, em22
        }, null, 2) + '\n');
    }
    console.log('Checked EM22 and EM44 Pascal scalar locals and direct-call value parameters');
} finally {
    compiler.dispose();
    runner.dispose();
    await rm(cwd, {recursive: true, force: true});
}

async function qualifyParameters(target, native, nativeOptions) {
    const word = target === 'em22' ? 2 : 4;
    const type = word === 2 ? 'int16' : 'int32';
    const flags = ['-m' + target, '-O0', '-NL', '-g'];
    const session = {runner, instructionLimit: 100000};
    const parameterFile = 'parameters.p';
    const parameterRequest = {language: 'pascal', target, optimize: 0, lineNumbers: true, debugSymbols: true,
        output: 'parameters.out', entrypoints: [parameterFile],
        files: {[parameterFile]: await readFile(new URL('pascal/parameters.p', import.meta.url), 'utf8')}};

    const parameters = await compiler.compile(parameterRequest);
    await writeFile(join(cwd, parameterFile), parameterRequest.files[parameterFile]);
    execFileSync(native, [...flags, '-c.k', '-o', 'parameters.k', parameterFile], nativeOptions);
    execFileSync(native, [...flags, '-o', 'parameters.out', parameterFile], nativeOptions);
    assert.deepEqual(Buffer.from(parameters.debugSymbols.compactEm), await readFile(join(cwd, 'parameters.k')));
    assert.deepEqual(Buffer.from(parameters.artifact), await readFile(join(cwd, 'parameters.out')));
    const {procedures} = parameters.debugSymbols;
    const top = procedures.find(procedure => procedure.emName === 'top');
    const inner = procedures.find(procedure => /^_\d+inner$/.test(procedure.emName));
    assert.equal(top.parameterBytes, 4 * word);
    assert.equal(inner.parameterBytes, 5 * word);
    assert.deepEqual(top.parameters, [
        {name: 'number', offset: 0, type}, {name: 'letter', offset: word, type: 'char'},
        {name: 'ready', offset: 2 * word, type: 'boolean'}
    ]);
    assert.deepEqual(inner.parameters, top.parameters.map(parameter => ({...parameter, offset: parameter.offset + word})));
    assert.deepEqual([top.locals, inner.locals], [[], []]);
    const parameterRun = await runner.run({artifact: parameters.artifact, instructionLimit: 100000});
    assert.equal(parameterRun.exitCode, 0);
    assert.equal(Buffer.from(parameterRun.stdout).toString(), '323\n323\n');
    const tool = name => resolve(sdkDir, 'lib/ack', name);
    assert.deepEqual(execFileSync(tool('em_int'), ['parameters.out'], nativeOptions), Buffer.from(parameterRun.stdout));
    const topLine = {file: parameterFile, line: 10};
    const parameterMap = await makePascalDebugMap(parameterRequest, parameters.artifact, {topLine});
    const parameterReplay = await openPascalDebugReplay({...session, request: parameterRequest,
        artifact: parameters.artifact, map: parameterMap, debugSymbols: parameters.debugSymbols});
    const topStop = await parameterReplay.run({breakpoints: [topLine]});
    assert.ok(top.startPC <= topStop.lineStop.nextPC && topStop.lineStop.nextPC < top.endPC);
    await assert.rejects(parameterReplay.readLocal(topStop.lineStop, 'number'), {code: 'UNKNOWN_DEBUG_LOCAL'});
    const readParameters = async stop => [
        await parameterReplay.readParameter(stop, 'Number'),
        await parameterReplay.readParameter(stop, 'letter'),
        await parameterReplay.readParameter(stop, 'ready')
    ];
    const topValues = await readParameters(topStop.lineStop);
    assert.deepEqual(topValues, [{name: 'number', type, value: -7},
        {name: 'letter', type: 'char', value: 'A'}, {name: 'ready', type: 'boolean', value: true}]);
    await assert.rejects(parameterReplay.readParameter(topStop.lineStop, 'destination'), {code: 'UNKNOWN_DEBUG_PARAMETER'});
    const misaligned = structuredClone(parameters.debugSymbols);
    misaligned.procedures.find(procedure => procedure.emName === 'top').parameters[0].offset++;
    await assert.rejects(openPascalDebugReplay({...session, request: parameterRequest,
        artifact: parameters.artifact, map: parameterMap, debugSymbols: misaligned}), {code: 'INVALID_DEBUG_SYMBOLS'});
    const wrongExtent = structuredClone(parameters.debugSymbols);
    wrongExtent.procedures.find(procedure => procedure.emName === 'top').parameterBytes = 3 * word;
    const rejectedReplay = await openPascalDebugReplay({...session, request: parameterRequest,
        artifact: parameters.artifact, map: parameterMap, debugSymbols: wrongExtent});
    const rejectedStop = await rejectedReplay.run({breakpoints: [topLine]});
    await assert.rejects(rejectedReplay.readParameter(rejectedStop.lineStop, 'number'), {code: 'UNAVAILABLE_DEBUG_PARAMETER'});
    const innerLine = {file: parameterFile, line: 6};
    const innerStop = await parameterReplay.run({after: topStop.lineStop.events, breakpoints: [innerLine]});
    const innerValues = await readParameters(innerStop.lineStop);
    assert.deepEqual(innerValues, [{name: 'number', type, value: -9},
        {name: 'letter', type: 'char', value: 'é'}, {name: 'ready', type: 'boolean', value: true}]);

    const cancelled = new AbortController();
    const pending = parameterReplay.readParameter(innerStop.lineStop, 'number', {signal: cancelled.signal});
    cancelled.abort();
    await assert.rejects(pending, {code: 'ABORTED'});
    const restart = await parameterReplay.run({breakpoints: [topLine]});
    assert.deepEqual(restart.lineStop, topStop.lineStop);
    assert.deepEqual(await parameterReplay.readParameter(restart.lineStop, 'number'), topValues[0]);

    // Compare the same argument bytes and stop identity on the native and Wasm interpreters.
    // The nested procedure's first word is the hidden static link.
    async function probe(image, point, offset, length, extent, hex) {
        const artifact = await readFile(join(cwd, image));
        const result = await runner.run({artifact, instructionLimit: session.instructionLimit,
            lineStop: {breakpoints: [point], arguments: {offset, length, extent}}});
        const stop = result.lineStop;
        assert.equal(result.exitCode, null);
        assert.equal(stop.file, point.file);
        assert.equal(stop.line, point.line);
        assert.deepEqual(stop.arguments, {offset, length, hex});
        const guest = spawnSync(tool('em_int'), [`-n${session.instructionLimit}`, `-B${point.line}:${point.file}`,
            `-A${offset}:${length}:${extent}`, image], {...nativeOptions, encoding: 'utf8'});
        assert.ifError(guest.error);
        assert.equal(guest.signal, 'SIGXCPU', guest.stderr);
        assert.equal(guest.stdout, '');
        assert.ok(guest.stderr.includes(
            `line stop: event ${stop.events}, instructions ${stop.instructionsExecuted}, line ${point.line}, ` +
            `frame ${stop.frame}, next EM PC ${stop.nextPC}, file ${point.file}\n`), guest.stderr);
        assert.ok(guest.stderr.endsWith(
            `frame arguments: offset ${offset}, length ${length}, hex ${hex ?? 'unavailable'}\n`), guest.stderr);
        return stop.arguments;
    }
    const topBytes = await probe('parameters.out', topLine, 0, 3 * word, top.parameterBytes,
        word === 2 ? 'f9ff41000100' : 'f9ffffff4100000001000000');
    const innerBytes = await probe('parameters.out', innerLine, word, 3 * word, inner.parameterBytes,
        word === 2 ? 'f7ffe9000100' : 'f7ffffffe900000001000000');
    const outside = await probe('parameters.out', topLine, 4 * word, word, 5 * word, null);
    await assert.rejects(parameterReplay.run({breakpoints: [topLine],
        arguments: {offset: 4 * word, length: word, extent: 4 * word}}), {code: 'INVALID_REQUEST'});

    execFileSync(tool('em_decode'), ['parameters.k', 'parameters.e'], nativeOptions);
    const readable = await readFile(join(cwd, 'parameters.e'), 'utf8');
    assert.match(readable, /^ cal \$top$/m);
    await writeFile(join(cwd, 'indirect.e'), readable.replace(/^ cal \$top$/m, ' lpi $top\n cai'));
    execFileSync(tool('em_encode'), ['indirect.e', 'indirect.k'], nativeOptions);
    execFileSync(native, ['-m' + target, '-.p', '-O0', '-o', 'indirect.out', 'indirect.k'], nativeOptions);
    const indirect = await probe('indirect.out', topLine, 0, word, top.parameterBytes, null);

    const {compactEm, ...symbolMetadata} = parameters.debugSymbols;
    assert.equal(sha(compactEm), symbolMetadata.compactEmSha256);
    assert.equal(sha(parameters.artifact), symbolMetadata.imageSha256);
    return {parameterRequest, parameterMap, symbolMetadata,
        stops: {top: {lineStop: topStop.lineStop, values: topValues, bytes: topBytes},
            inner: {lineStop: innerStop.lineStop, values: innerValues, bytes: innerBytes}},
        controls: {mismatchedExtent: outside, indirectCall: indirect, cancellation: 'ABORTED',
            misalignedSymbol: 'INVALID_DEBUG_SYMBOLS', crossingSpan: 'INVALID_REQUEST',
            byReference: 'UNKNOWN_DEBUG_PARAMETER',
            wrongMetadataExtent: 'UNAVAILABLE_DEBUG_PARAMETER'},
        stdout: Buffer.from(parameterRun.stdout).toString(), exitCode: parameterRun.exitCode
    };
}
