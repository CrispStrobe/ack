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
    const qualified = await compiler.compile({...request, debugSymbols: true});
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
    let after = 0;
    let frame;
    for (const [index, offset, hex] of [[0, -4, '0b000000'], [1, -8, '16000000']]) {
        const {lineStop, exitCode} = await runner.run({artifact,
            lineStop: {after, breakpoints: [{file: 'nested/print.p.inc', line: 1}], locals: {offset, length: 4}}});
        assert.equal(exitCode, null);
        const scope = debugSymbols.procedures.find(({startPC, endPC}) => startPC <= lineStop.nextPC && lineStop.nextPC < endPC);
        assert.deepEqual(scope, scopes[index]);
        assert.equal(scope.frameBytes, -offset);
        assert.equal(lineStop.locals.hex, hex);
        assert.equal(lineStop.frame, frame ?? lineStop.frame);
        frame = lineStop.frame;
        after = lineStop.events;
    }
    const enabled = {...request, debugSymbols: true};
    for (const options of [{optimize: 1}, {lineNumbers: false},
        {target: 'em22', pascalProvider: undefined}, {debugSymbols: 'yes'}]) {
        await assert.rejects(compiler.compile({...enabled, ...options}, {timeoutMs: 1}), {code: 'UNSUPPORTED_OPTION'});
    }
    await assert.rejects(compiler.compile({...enabled, files: {...files, 'ownership.k': 'auxiliary file'}},
        {timeoutMs: 1}), {code: 'INVALID_REQUEST'});
    console.log('EM44 Pascal transported native-identical compact EM and image-bound procedure ranges');
} finally {
    compiler.dispose();
    runner.dispose();
    await rm(cwd, {recursive: true, force: true});
}
