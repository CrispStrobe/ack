import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {mkdir, mkdtemp, readFile, rm, writeFile} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {dirname, join, resolve, sep} from 'node:path';
import {pathToFileURL} from 'node:url';

const [packageDir, sdkDir, receipt] = process.argv.slice(2);
assert.ok(packageDir && sdkDir && receipt,
    'Usage: node tests/wasm/pascal-debug.mjs PACKAGE NATIVE_ACKDIR RECEIPT.json');
const baseURL = pathToFileURL(resolve(packageDir) + sep);
const sha = data => createHash('sha256').update(data).digest('hex');
const manifest = await readFile(new URL('manifest.json', baseURL));
const {source: packageSource, files: packageFiles} = JSON.parse(manifest);
const helperURL = new URL('pascal-debug-map.mjs', baseURL);
const helper = await readFile(helperURL);
const helperSha256 = sha(helper);
assert.deepEqual(packageFiles.find(file => file.path === 'pascal-debug-map.mjs'), {
    path: 'pascal-debug-map.mjs', bytes: helper.length, sha256: helperSha256
});
assert.deepEqual(helper, await readFile(new URL(
    '../../examples/brickwright/pascal-debug-map.mjs', import.meta.url)));
const {makePascalDebugMap, openPascalDebugReplay} = await import(helperURL);
const {createCompiler} = await import(new URL('ack.mjs', baseURL));
const {createEmRunner} = await import(new URL('em.mjs', baseURL));
const compiler = createCompiler({baseURL});
const runner = createEmRunner({baseURL});
const files = {
    'main.p': [
        'program debug(output);',
        'var result: integer;',
        'procedure addtwo(var value: integer); extern;',
        'procedure outer(base: integer);',
        '  procedure inner;',
        '  begin',
        "    {$I 'lib/body.p.inc'}",
        '    addtwo(result)',
        '  end;',
        'begin',
        '  inner',
        'end;',
        'begin',
        '  outer(40);',
        '  writeln(result:1)',
        'end.'
    ].join('\n') + '\n',
    'lib/body.p.inc': '    result := base;\n',
    'provider/math.c': 'void addtwo(int *value) { *value += 2; }\n'
};
const options = {language: 'pascal', target: 'em44', optimize: 0, lineNumbers: true,
    entrypoints: ['main.p'], output: 'program.out', pascalProvider: {
        schemaVersion: 1, id: 'pascal-debug-fixture', model: 'em44', sources: ['provider/math.c']
    }};
const spans = {
    caller: {file: 'main.p', line: 14},
    outer: {file: 'main.p', line: 11},
    include: {file: 'lib/body.p.inc', line: 1},
    nested: {file: 'main.p', line: 8},
    returned: {file: 'main.p', line: 15}
};
const cwd = await mkdtemp(join(tmpdir(), 'ack-pascal-debug-'));
try {
    const request = {...options, files};
    const {artifact} = await compiler.compile(request);
    const instructionLimit = 100000;
    const map = await makePascalDebugMap(request, artifact, spans);
    const session = {runner, request, artifact, map, instructionLimit};
    const replay = await openPascalDebugReplay(session);
    const reverseKeys = object => Object.fromEntries(Object.entries(object).reverse());
    const reordered = reverseKeys({...request, pascalProvider: reverseKeys(request.pascalProvider)});
    assert.deepEqual((await openPascalDebugReplay({...session, request: reordered})).spans, spans);
    const hit = async (lineStop, span) => {
        const run = await replay.run(lineStop);
        assert.equal(run.exitCode, null, `Expected a line stop at ${span.file}:${span.line}`);
        assert.deepEqual({file: run.lineStop.file, line: run.lineStop.line}, span);
        return {...run.lineStop, request: lineStop};
    };
    const {caller, outer: outerLine, include, nested, returned} = replay.spans;
    const main = await hit({breakpoints: [caller]}, caller);
    const outer = await hit({after: main.events, step: 'into'}, outerLine);
    const body = await hit({after: outer.events, breakpoints: [include]}, include);
    const inner = await hit({after: body.events, step: 'into'}, nested);
    const over = await hit({after: main.events, step: 'over', frame: main.frame}, returned);
    const out = await hit({after: body.events, step: 'out', frame: body.frame}, returned);
    assert.ok(body.frame < outer.frame && outer.frame < main.frame);
    assert.equal(inner.frame, body.frame);
    assert.equal(over.frame, main.frame);
    assert.equal(out.frame, main.frame);

    const abort = new AbortController();
    const interrupted = replay.run(undefined, {signal: abort.signal});
    abort.abort();
    await assert.rejects(interrupted, {code: 'ABORTED'});
    const finished = await replay.run({after: over.events, breakpoints: [{file: 'lib/body.p.inc', line: 7}]});
    assert.equal(finished.lineStop, null);
    assert.deepEqual([Buffer.from(finished.stdout).toString(), finished.exitCode], ['42\n', 0]);
    assert.deepEqual(await hit(main.request, caller), main);

    const staleImage = Uint8Array.from(artifact);
    staleImage[staleImage.length - 1] ^= 1;
    for (const change of [
        {artifact: staleImage},
        {request: {...request, files: {...files, 'lib/body.p.inc': files['lib/body.p.inc'] + '\n'}}},
        {request: {...request, files: {...files, 'provider/math.c': files['provider/math.c'].replace('2', '3')}}},
        {request: {...request, pascalProvider: {...options.pascalProvider, id: 'different-provider'}}},
        {request: {...request, defines: {DEBUG_FIXTURE: null}}}
    ]) {
        await assert.rejects(openPascalDebugReplay({...session, ...change}), {code: 'STALE_DEBUG_MAP'});
    }
    await assert.rejects(openPascalDebugReplay({...session, request: {...request, optimize: 1}}),
        {code: 'UNSUPPORTED_DEBUG_BUILD'});
    await assert.rejects(openPascalDebugReplay({...session, map: {...map, schemaVersion: 2}}),
        {code: 'UNSUPPORTED_DEBUG_MAP'});
    await assert.rejects(makePascalDebugMap(request, artifact, {missing: {file: 'main.p', line: 999}}),
        {code: 'INVALID_DEBUG_SPAN'});

    for (const [file, contents] of Object.entries(files)) {
        const path = join(cwd, file);
        await mkdir(dirname(path), {recursive: true});
        await writeFile(path, contents);
    }
    const native = resolve(sdkDir, 'bin/ack');
    const interpreter = resolve(sdkDir, 'lib/ack/em_int');
    const nativeArgs = ['-mem44', '-O0', '-NL', '-.p', '-Iprovider/include',
        'main.p', 'provider/math.c', '-o', 'program.out'];
    const nativeOptions = {cwd, env: {...process.env, ACKDIR: resolve(sdkDir)}, timeout: 30000};
    execFileSync(native, nativeArgs, nativeOptions);
    assert.deepEqual(await readFile(join(cwd, 'program.out')), Buffer.from(artifact));
    assert.equal(execFileSync(interpreter, ['program.out'], nativeOptions).toString(), '42\n');

    await writeFile(receipt, JSON.stringify({
        schemaVersion: 1, packageSource, manifestSha256: sha(manifest), helperSha256,
        options, nativeArgs, instructionLimit, nativeRunnerSha256: sha(await readFile(interpreter)),
        map, stops: {main, outer, body, inner, over, out}, stdout: '42\n', exitCode: 0
    }, null, 2) + '\n');
    console.log('EM44 Pascal source stops, map freshness, replay and native image parity passed');
} finally {
    compiler.dispose();
    runner.dispose();
    await rm(cwd, {recursive: true, force: true});
}
