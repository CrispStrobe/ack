import assert from 'node:assert/strict';
import {execFileSync, spawnSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {mkdir, mkdtemp, readFile, rm, writeFile} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {dirname, join, resolve, sep} from 'node:path';
import {pathToFileURL} from 'node:url';

const [packageDir, sdkDir, receipt, target = 'em44'] = process.argv.slice(2);
assert.ok(packageDir && sdkDir && receipt && ['em22', 'em44'].includes(target),
    'Usage: node tests/wasm/pascal-debug.mjs PACKAGE NATIVE_ACKDIR RECEIPT.json [em22|em44]');
const small = target === 'em22';
const word = small ? 2 : 4;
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
const options = {language: 'pascal', target, optimize: 0, lineNumbers: true,
    entrypoints: ['main.p'], output: 'program.out', pascalProvider: {
        schemaVersion: 1, id: 'pascal-debug-fixture', model: target, sources: ['provider/math.c']
    }};
const spans = {
    caller: {file: 'main.p', line: 14},
    outer: {file: 'main.p', line: 11},
    include: {file: 'lib/body.p.inc', line: 1},
    nested: {file: 'main.p', line: 8},
    returned: {file: 'main.p', line: 15}
};
// These offsets belong to this unoptimized fixture. Compare raw bytes instead
// of inferring variable names or storage layout from a line map.
const frameSource = [
    'program framedebug(output);',
    'procedure inspect;',
    'var first, second: integer;',
    'begin',
    small ? '  first := 258;' : '  first := 16909060;',
    '  second := -7;',
    '  writeln(first + second:1)',
    'end;',
    'begin',
    '  inspect',
    'end.'
].join('\n') + '\n';

function assertNativeLineStop(interpreter, args, image, nativeOptions, stop) {
    const guest = spawnSync(interpreter, [...args, image], {...nativeOptions, encoding: 'utf8'});
    assert.ifError(guest.error);
    assert.equal(guest.signal, 'SIGXCPU', guest.stderr);
    assert.equal(guest.stdout, '');
    assert.ok(guest.stderr.includes(
        `line stop: event ${stop.events}, instructions ${stop.instructionsExecuted}, line ${stop.line}, ` +
        `frame ${stop.frame}, next EM PC ${stop.nextPC}, file ${stop.file}\n`), guest.stderr);
    return guest.stderr;
}

async function qualifyFrameLocals(native, interpreter, nativeOptions, instructionLimit) {
    const file = 'frame.p';
    const output = 'frame.out';
    const size = word * 2;
    const first = small ? '0201' : '04030201';
    const second = small ? 'f9ff' : 'f9ffffff';
    const unknown = '??'.repeat(word);
    const rows = [
        ['caller', 10, null],
        ['initial', 5, unknown + unknown],
        ['betweenAssignments', 6, unknown + first],
        ['assigned', 7, second + first]
    ];
    const spans = Object.fromEntries(rows.map(([name, line]) => [name, {file, line}]));
    const request = {language: 'pascal', target, optimize: 0, lineNumbers: true, debugSymbols: true,
        entrypoints: [file], output, files: {[file]: frameSource}};
    const {artifact, debugSymbols} = await compiler.compile(request);
    const map = await makePascalDebugMap(request, artifact, spans);
    const session = {runner, request, artifact, map, instructionLimit, debugSymbols};
    const other = small ? 'em44' : 'em22';
    await assert.rejects(makePascalDebugMap({...request, target: other}, artifact, spans),
        {code: 'STALE_DEBUG_MAP'});
    const replay = await openPascalDebugReplay(session);
    const {cwd} = nativeOptions;
    await writeFile(join(cwd, file), frameSource);
    const flags = ['-m' + target, '-O0', '-NL', '-g'];
    const nativeArgs = [...flags, file, '-o', output];
    execFileSync(native, nativeArgs, nativeOptions);
    assert.deepEqual(await readFile(join(cwd, output)), Buffer.from(artifact));
    execFileSync(native, [...flags, '-c.k', '-o', 'frame.k', file], nativeOptions);
    assert.deepEqual(await readFile(join(cwd, 'frame.k')), Buffer.from(debugSymbols.compactEm));

    const type = small ? 'int16' : 'int32';
    const named = {};
    for (const change of [{type: small ? 'int32' : 'int16'}, {offset: -1}, {offset: -size - word}]) {
        const bad = structuredClone(debugSymbols);
        Object.assign(bad.procedures.find(p => p.locals.length).locals[0], change);
        await assert.rejects(openPascalDebugReplay({...session, debugSymbols: bad}), {code: 'INVALID_DEBUG_SYMBOLS'});
    }
    const oversized = structuredClone(debugSymbols);
    Object.assign(oversized.procedures[0], {parameterBytes: 2 ** (8 * word), parameters: []});
    await assert.rejects(openPascalDebugReplay({...session, debugSymbols: oversized}), {code: 'INVALID_DEBUG_SYMBOLS'});
    const noArgs = await replay.run({breakpoints: [spans.assigned], arguments: {offset: 0, length: word, extent: word}});
    assert.deepEqual(noArgs.lineStop.arguments, {offset: 0, length: word, hex: null});

    const stops = {};
    for (const [name, line, hex] of rows) {
        const lineStop = {breakpoints: [replay.spans[name]], locals: {offset: -size, length: size}};
        const result = await replay.run(lineStop);
        const stop = result.lineStop;
        assert.equal(result.exitCode, null);
        assert.equal(stop.line, line);
        assert.equal(stop.file, file);
        assert.equal(result.stdout.length, 0);
        assert.equal(result.stderr.length, 0);
        assert.deepEqual(stop.locals, {offset: -size, length: size, hex});

        const stderr = assertNativeLineStop(interpreter, [`-B${line}:${file}`, `-V${size}:${size}`], output, nativeOptions, stop);
        assert.ok(stderr.endsWith(`frame locals: offset -${size}, length ${size}, hex ${hex ?? 'unavailable'}\n`), stderr);
        if (name !== 'caller') {
            const values = [await replay.readLocal(stop, 'First'), await replay.readLocal(stop, 'second')];
            assert.deepEqual(values, [
                {name: 'first', type, value: name === 'initial' ? null : small ? 258 : 16909060},
                {name: 'second', type, value: name === 'assigned' ? -7 : null}
            ]);
            named[name] = values;
        }
        stops[name] = {...stop, request: lineStop};
    }
    assert.ok(stops.initial.frame < stops.caller.frame);
    assert.equal(stops.betweenAssignments.frame, stops.initial.frame);
    assert.equal(stops.assigned.frame, stops.initial.frame);

    await assert.rejects(replay.run({breakpoints: [spans.assigned], locals: {offset: -65, length: 65}}),
        {code: 'INVALID_REQUEST'});
    const abort = new AbortController();
    const cancelled = replay.run({after: stops.initial.events, step: 'into', locals: stops.initial.request.locals},
        {signal: abort.signal});
    abort.abort();
    await assert.rejects(cancelled, {code: 'ABORTED'});
    const {request: initialRequest, ...initialStop} = stops.initial;
    const again = await replay.run(initialRequest);
    assert.deepEqual(again.lineStop, initialStop);
    assert.deepEqual(await replay.readLocal(again.lineStop, 'first'), named.initial[0]);

    replay.cancel();
    await assert.rejects(replay.readLocal(again.lineStop, 'first'), {name: 'AbortError', code: 'ABORTED'});
    await assert.rejects(replay.run(initialRequest), {name: 'AbortError', code: 'ABORTED'});
    const fresh = await openPascalDebugReplay(session);
    await assert.rejects(fresh.readLocal(again.lineStop, 'first'), {code: 'INVALID_DEBUG_STOP'});
    const restarted = await fresh.run(initialRequest);
    assert.deepEqual(restarted.lineStop, initialStop);
    const finished = await fresh.run({after: stops.assigned.events, step: 'into'});
    assert.equal(finished.lineStop, null);
    assert.equal(finished.exitCode, 0);
    const stdout = Buffer.from(finished.stdout).toString();
    assert.equal(stdout, small ? '251\n' : '16909053\n');
    assert.equal(execFileSync(interpreter, [output], nativeOptions).toString(), stdout);
    return {request, map, nativeArgs, stops, named, compactEmSha256: sha(debugSymbols.compactEm),
        stdout, exitCode: 0, interruptedReplay: 'ABORTED', cancelledSession: 'ABORTED'};
}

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
        {request: {...request, target: small ? 'em44' : 'em22'}},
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
    const nativeArgs = ['-m' + target, '-O0', '-NL', '-.p', '-Iprovider/include',
        'main.p', 'provider/math.c', '-o', 'program.out'];
    const nativeOptions = {cwd, env: {...process.env, ACKDIR: resolve(sdkDir)}, timeout: 30000};
    execFileSync(native, nativeArgs, nativeOptions);
    assert.deepEqual(await readFile(join(cwd, 'program.out')), Buffer.from(artifact));
    assert.equal(execFileSync(interpreter, ['program.out'], nativeOptions).toString(), '42\n');

    const nativeStepping = {};
    for (const [name, stop, args] of [
        ['main', main, ['-B14:main.p']],
        ['outer', outer, [`-E${main.events}`, '-Si']],
        ['body', body, [`-E${outer.events}`, '-B1:lib/body.p.inc']],
        ['inner', inner, [`-E${body.events}`, '-Si']],
        ['over', over, [`-E${main.events}`, `-So${main.frame}`]],
        ['out', out, [`-E${body.events}`, `-Su${body.frame}`]]
    ]) {
        assertNativeLineStop(interpreter, [`-n${instructionLimit}`, ...args], 'program.out', nativeOptions, stop);
        nativeStepping[name] = args;
    }

    // The last permitted instruction can deliver the stop. One instruction
    // less must end the run through the budget path in both adapters.
    const bodyLimit = body.instructionsExecuted;
    const {request: bodyRequest, ...bodyStop} = body;
    const runBody = limit => runner.run({artifact, instructionLimit: limit, lineStop: bodyRequest});
    assert.deepEqual((await runBody(bodyLimit)).lineStop, bodyStop);
    assertNativeLineStop(interpreter, [`-n${bodyLimit}`, ...nativeStepping.body], 'program.out', nativeOptions, body);
    const shortLimit = bodyLimit - 1;
    let budgetStop;
    await assert.rejects(runBody(shortLimit), error => {
        assert.equal(error.code, 'INSTRUCTION_LIMIT');
        assert.equal(error.instructionsExecuted, shortLimit);
        assert.ok(Number.isSafeInteger(error.nextPC) && error.nextPC >= 0);
        budgetStop = {instructionLimit: shortLimit, instructionsExecuted: error.instructionsExecuted,
            nextPC: error.nextPC};
        return true;
    });
    const nativeBudget = spawnSync(interpreter, [`-n${shortLimit}`, ...nativeStepping.body, 'program.out'],
        {...nativeOptions, encoding: 'utf8'});
    assert.ifError(nativeBudget.error);
    assert.equal(nativeBudget.signal, 'SIGXCPU', nativeBudget.stderr);
    assert.equal(nativeBudget.stdout, '');
    assert.ok(nativeBudget.stderr.includes(`instruction limit of ${shortLimit} exceeded (` +
        `${shortLimit} executed, next EM PC ${budgetStop.nextPC})\n`), nativeBudget.stderr);
    assert.ok(!nativeBudget.stderr.includes('line stop:'), nativeBudget.stderr);
    assert.deepEqual((await runBody(bodyLimit)).lineStop, bodyStop);
    assertNativeLineStop(interpreter, [`-n${bodyLimit}`, ...nativeStepping.body], 'program.out', nativeOptions, body);

    const frameInspection = await qualifyFrameLocals(native, interpreter, nativeOptions, instructionLimit);
    await writeFile(receipt, JSON.stringify({
        schemaVersion: 1, packageSource, manifestSha256: sha(manifest), helperSha256,
        options, files, nativeArgs, instructionLimit, nativeRunnerSha256: sha(await readFile(interpreter)),
        map, stops: {main, outer, body, inner, over, out}, stdout: '42\n', exitCode: 0,
        nativeStepping, budgetBoundary: {exactLimit: bodyLimit, ...budgetStop}, frameInspection
    }, null, 2) + '\n');
    console.log(target.toUpperCase() + ' Pascal native/Wasm step and budget parity, frame locals, map freshness and recovery passed');
} finally {
    compiler.dispose();
    runner.dispose();
    await rm(cwd, {recursive: true, force: true});
}
