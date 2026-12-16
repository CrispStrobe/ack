import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {mkdir, mkdtemp, readFile, rm, writeFile} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {dirname, join, resolve, sep} from 'node:path';
import {pathToFileURL} from 'node:url';

const [packageDir, sdkDir] = process.argv.slice(2);
assert.ok(packageDir && sdkDir, 'Usage: node tests/wasm/pascal-debug-transport.mjs PACKAGE NATIVE_ACKDIR');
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

    const scalarFile = 'scalars.p';
    const scalarRequest = {...enabled, pascalProvider: undefined, entrypoints: [scalarFile], files: {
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
    assert.deepEqual(await scalarReplay.readLocal(assigned.lineStop, 'number'), {name: 'number', type: 'int32', value: -17});
    await assert.rejects(scalarReplay.readLocal(assigned.lineStop, 'count'), {code: 'UNKNOWN_DEBUG_LOCAL'});
    const reset = await scalarReplay.run({breakpoints: [scalarSpans.reset]});
    assert.deepEqual(await scalarReplay.readLocal(reset.lineStop, 'ready'), {name: 'ready', type: 'boolean', value: false});
    assert.deepEqual(await scalarReplay.readLocal(reset.lineStop, 'letter'), {name: 'letter', type: 'char', value: '\0'});
    const invalid = await scalarReplay.run({breakpoints: [scalarSpans.invalid]});
    await assert.rejects(scalarReplay.readLocal(invalid.lineStop, 'ready'), {code: 'INVALID_DEBUG_LOCAL_VALUE'});
    await assert.rejects(scalarReplay.readLocal(invalid.lineStop, 'letter'), {code: 'INVALID_DEBUG_LOCAL_VALUE'});

    for (const options of [{optimize: 1}, {lineNumbers: false},
        {target: 'em22', pascalProvider: undefined}, {debugSymbols: 'yes'}]) {
        await assert.rejects(compiler.compile({...enabled, ...options}, {timeoutMs: 1}), {code: 'UNSUPPORTED_OPTION'});
    }
    await assert.rejects(compiler.compile({...enabled, files: {...files, 'ownership.k': 'auxiliary file'}},
        {timeoutMs: 1}), {code: 'INVALID_REQUEST'});
    console.log('EM44 Pascal transported native-identical compact EM and replayed image-bound scalar locals by name');
} finally {
    compiler.dispose();
    runner.dispose();
    await rm(cwd, {recursive: true, force: true});
}
