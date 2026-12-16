/* Live external-EM ingress through the Wasm compiler and the public EM runner.
 *
 * node tests/wasm/external-em.mjs --package DIR --output DIR
 *     [--native-ackdir STAGING] [--linux386-runner qemu-i386] [--pc86-emu FILE]
 *
 * The fixtures print known transcripts. Native ACK supplies compact (.k)
 * inputs and the byte oracle; the optional linux386 runner executes ELF output.
 */
import assert from 'node:assert/strict';
import {spawnSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {writeFileSync} from 'node:fs';
import {mkdir, readFile, rm, writeFile} from 'node:fs/promises';
import {resolve} from 'node:path';
import {fileURLToPath, pathToFileURL} from 'node:url';

const args = {};
for (let i = 2; i < process.argv.length; i += 2) {
    assert.ok(['--package', '--output', '--native-ackdir', '--linux386-runner', '--pc86-emu'].includes(process.argv[i])
        && process.argv[i + 1], 'usage: --package DIR --output DIR [--native-ackdir DIR] [--linux386-runner FILE] [--pc86-emu FILE]');
    args[process.argv[i]] = resolve(process.argv[i + 1]);
}
assert.ok(args['--package'] && args['--output'], '--package and --output are required');
const packageURL = pathToFileURL(args['--package'] + '/');
const {createCompiler, getCompilerCapabilities} = await import(new URL('ack.mjs', packageURL));
const {createEmRunner} = await import(new URL('em.mjs', packageURL));
const {createCpmRunner} = await import(new URL('cpm.mjs', packageURL));
const {compilerCapabilities} = await import(new URL('runtime.mjs', packageURL));
const externalOnly = (await getCompilerCapabilities({baseURL: packageURL})).profile === 'external-em';
const out = args['--output'];
await rm(out, {recursive: true, force: true});
await mkdir(out, {recursive: true});
const fixture = await readFile(new URL('../external-em/program.e', import.meta.url));
const expected = await readFile(new URL('../external-em/program.stdout', import.meta.url));
const fixture22 = await readFile(new URL('../external-em/program22.e', import.meta.url));
const expected22 = await readFile(new URL('../external-em/program22.stdout', import.meta.url), 'latin1');
const sha = bytes => createHash('sha256').update(bytes).digest('hex');
const results = [];
async function control(name, action) {
    try { results.push({name, status: 'passed', ...(await action() ?? {})}); }
    catch (error) { results.push({name, status: 'failed', code: error.code, message: String(error.message).slice(0, 2000)}); }
}
const compile = async (files, target = 'em44', optimize = 0, model = 'em44') => {
    const compiler = createCompiler({baseURL: packageURL, timeoutMs: 120000});
    try {
        return await compiler.compile({language: 'em', model, runtime: 'c', target, optimize, files});
    } finally { compiler.dispose(); }
};
const runner = createEmRunner({baseURL: packageURL, timeoutMs: 60000});
const cpm = createCpmRunner({baseURL: packageURL, timeoutMs: 60000});
const exact = result => {
    assert.equal(result.exitCode, 42, 'exit status');
    assert.equal(Buffer.from(result.stdout).toString('latin1'), expected.toString('latin1'), 'stdout');
};
const native = (argv, cwd) => {
    const result = spawnSync(resolve(args['--native-ackdir'], 'bin/ack'), argv, {cwd,
        env: {...process.env, ACKDIR: args['--native-ackdir']}, encoding: 'latin1'});
    assert.equal(result.status, 0, 'native ack: ' + result.stderr);
};
const nativeDir = resolve(out, 'native');
await mkdir(nativeDir, {recursive: true});
await writeFile(resolve(nativeDir, 'program.e'), fixture);
await writeFile(resolve(nativeDir, 'program22.e'), fixture22);

await control('capability-declared', async () => {
    const caps = await getCompilerCapabilities({baseURL: packageURL});
    assert.deepEqual(caps.externalEm?.models, {
        em22: {word: 2, pointer: 2, targets: ['em22', 'cpm', 'pc86', 'msdos86']},
        em44: {word: 4, pointer: 4, targets: ['em44', 'linux386']},
    });
    assert.deepEqual(caps.externalEm.runtimes, ['c']);
    return {targets: caps.externalEm.targets};
});
await control('optional-models-and-targets', async () => {
    const manifest = JSON.parse(await readFile(new URL('manifest.json', packageURL)));
    const caps = manifest.capabilities;
    caps.externalEm = {models: {em44: {word: 4, pointer: 4}}, runtimes: ['c'], targets: ['em44']};
    if (externalOnly) {
        assert.throws(() => compilerCapabilities(manifest), {code: 'INVALID_PACKAGE'});
        delete caps.profile;
        caps.languages = ['c'];
        for (const detail of Object.values(caps.targetDetails)) detail.languages = ['c'];
    }
    assert.deepEqual(compilerCapabilities(manifest).externalEm.models.em44.targets, ['em44']);
    caps.externalEm = {models: {em22: {word: 2, pointer: 2, targets: ['cpm']}}, runtimes: ['c'], targets: ['cpm']};
    assert.deepEqual(compilerCapabilities(manifest).externalEm.models.em22.targets, ['cpm']);
    caps.externalEm.models.em22.targets = ['linux386'];
    assert.throws(() => compilerCapabilities(manifest), {code: 'INVALID_PACKAGE'});
    caps.externalEm.models.em22.targets = ['cpm'];
    caps.targetDetails.cpm.stages = caps.targetDetails.cpm.stages.filter(path => !path.endsWith('/em_encode'));
    assert.throws(() => compilerCapabilities(manifest), {code: 'INVALID_PACKAGE'});
});
const images = {};
for (const optimize of [0, 1]) {
    await control(`readable-em44-O${optimize}`, async () => {
        const result = await compile({'program.e': fixture}, 'em44', optimize);
        images[optimize] = result.artifact;
        assert.ok(result.stages.some(stage => stage.program.endsWith('em_encode')), 'em_encode stage ran');
        const run = await runner.run({artifact: result.artifact});
        exact(run);
        if (args['--native-ackdir']) {
            native(['-mem44', '-O' + optimize, '-.c', 'program.e', '-o', `em44-O${optimize}.out`], nativeDir);
            assert.equal(sha(result.artifact), sha(await readFile(resolve(nativeDir, `em44-O${optimize}.out`))),
                'Wasm and native EM44 images differ');
        }
        return {artifactSha256: sha(result.artifact), stdoutSha256: sha(run.stdout)};
    });
}
await control('fresh-state-repeat', async () => {
    const first = await runner.run({artifact: images[0]});
    const second = await runner.run({artifact: images[0]});
    exact(first); exact(second);
    assert.deepEqual(Object.keys(second.files), Object.keys(first.files));
});
for (const optimize of [0, 1]) {
    await control(`readable-linux386-O${optimize}`, async () => {
        const result = await compile({'program.e': fixture}, 'linux386', optimize);
        const file = resolve(out, `linux386-O${optimize}.exe`);
        await writeFile(file, result.artifact, {mode: 0o755});
        const detail = {artifactSha256: sha(result.artifact)};
        if (args['--native-ackdir']) {
            native(['-mlinux386', '-O' + optimize, '-.c', 'program.e', '-o', `linux386-O${optimize}.exe`], nativeDir);
            assert.equal(detail.artifactSha256, sha(await readFile(resolve(nativeDir, `linux386-O${optimize}.exe`))),
                'Wasm and native linux386 executables differ');
            detail.nativeBytes = 'equal';
        }
        if (args['--linux386-runner']) {
            const run = spawnSync(args['--linux386-runner'], [file], {encoding: 'latin1', timeout: 30000});
            assert.equal(run.status, 42, 'linux386 exit');
            assert.equal(run.stdout, expected.toString('latin1'), 'linux386 stdout');
            detail.executed = true;
        }
        return detail;
    });
}
if (args['--native-ackdir']) {
    await control('compact-em44', async () => {
        native(['-mem44', '-c.k', 'program.e'], nativeDir);
        const result = await compile({'program.k': await readFile(resolve(nativeDir, 'program.k'))});
        exact(await runner.run({artifact: result.artifact}));
    });
}
// Boot a pc86 image on ACK's emulator and return its console between the
// boot banner and the halt marker (tests/external-em/check.py run_pc86).
function pc86Console(artifact, name) {
    const file = resolve(out, name);
    writeFileSync(file, artifact);
    const oracle = fileURLToPath(new URL('../external-em/check.py', import.meta.url));
    const result = spawnSync('python3', ['-B', '-c', `
from pathlib import Path
import runpy
import sys
oracle, emulator, image = sys.argv[1:]
body, raw = runpy.run_path(oracle)['run_pc86'](emulator, image, Path(image).parent, timeout=15)
if body is None:
    sys.stderr.buffer.write(raw[:4096])
    sys.exit(1)
sys.stdout.buffer.write(body)
`, oracle, args['--pc86-emu'], file], {timeout: 20000});
    assert.ifError(result.error);
    assert.equal(result.status, 0, 'pc86 console: ' + result.stderr.toString('latin1'));
    return result.stdout;
}
async function run22(artifact, target) {
    if (target === 'msdos86') {
        assert.ok(artifact.length > 0 && artifact.length <= 0xff00);
        assert.ok(!['MZ', 'ZM', '\x7fELF'].some(magic => Buffer.from(artifact).subarray(0, magic.length)
            .equals(Buffer.from(magic))));
        return {artifactSha256: sha(artifact)};
    }
    if (target === 'pc86') {
        assert.ok(artifact.length > 512 && artifact.length <= 512 + 0x10000);
        assert.deepEqual([...artifact.subarray(510, 512)], [0x55, 0xaa]);
        const detail = {artifactSha256: sha(artifact)};
        if (args['--pc86-emu']) {
            const stdout = pc86Console(artifact, 'pc86-wasm.img');
            assert.equal(stdout.toString('latin1'), expected22.replaceAll('\n', '\n\r'));
            detail.stdoutSha256 = sha(stdout);
        }
        return detail;
    }
    const result = await (target === 'em22' ? runner : cpm).run({artifact});
    if (target === 'em22') {
        assert.equal(result.exitCode, 42);
        assert.equal(result.model, 'em22');
        assert.equal(result.target, 'em22');
    }
    const stdout = target === 'cpm' ? expected22.replaceAll('\n', '\r\n') : expected22;
    assert.equal(Buffer.from(result.stdout).toString('latin1'), stdout);
    return {artifactSha256: sha(artifact), stdoutSha256: sha(result.stdout)};
}
for (const [target, file] of [['em22', 'em22.out'], ['cpm', 'em22.com'], ['pc86', 'em22.img'], ['msdos86', 'em22-dos.com']]) {
    for (const optimize of [0, 1]) {
        await control(`readable-em22-${target}-O${optimize}`, async () => {
            const result = await compile({'program22.e': fixture22}, target, optimize, 'em22');
            assert.ok(result.stages.some(stage => stage.program.endsWith('em_encode')), 'em_encode stage ran');
            const detail = await run22(result.artifact, target);
            if (args['--native-ackdir']) {
                native(['-m' + target, '-O' + optimize, '-.c', 'program22.e', '-o', file], nativeDir);
                assert.equal(detail.artifactSha256, sha(await readFile(resolve(nativeDir, file))));
                detail.nativeBytes = 'equal';
            }
            return detail;
        });
    }
    if (args['--native-ackdir']) {
        await control(`compact-em22-${target}`, async () => {
            native(['-m' + target, '-c.k', 'program22.e'], nativeDir);
            const result = await compile({'program22.k': await readFile(resolve(nativeDir, 'program22.k'))},
                target, 0, 'em22');
            const detail = await run22(result.artifact, target);
            if (target === 'msdos86') {
                native(['-m' + target, '-O0', '-.c', 'program22.k', '-o', file], nativeDir);
                assert.equal(detail.artifactSha256, sha(await readFile(resolve(nativeDir, file))));
                detail.nativeBytes = 'equal';
            }
            return detail;
        });
    }
}
// EM linked with a C module in one request: EM calls C, C calls back into EM.
const mixedC = await readFile(new URL('../external-em/mixed_c.c', import.meta.url));
const mixedStdout = await readFile(new URL('../external-em/mixed.stdout', import.meta.url), 'latin1');
for (const [model, target] of [['em44', 'em44'], ['em44', 'linux386'], ['em22', 'em22'], ['em22', 'cpm'],
    ['em22', 'pc86'], ['em22', 'msdos86']]) {
    if (externalOnly) {
        await control('external-only-refusal-and-recovery-' + target, async () => {
            const compiler = createCompiler({baseURL: packageURL, timeoutMs: 120000});
            const files = {'program.e': model === 'em22' ? fixture22 : fixture};
            try {
                await assert.rejects(compiler.compile({language: 'em', model, runtime: 'c', target,
                    files: {...files, 'mixed_c.c': mixedC}, entrypoints: ['program.e', 'mixed_c.c']}),
                    {code: 'UNSUPPORTED_LANGUAGE'});
                await assert.rejects(compiler.compile({language: 'c', target, files: {'c.c': mixedC}}),
                    {code: 'UNSUPPORTED_LANGUAGE'});
                const result = await compiler.compile({language: 'em', model, runtime: 'c', target, files});
                assert.ok(result.artifact.length > 0);
            } finally { compiler.dispose(); }
        });
        continue;
    }
    const source = `mixed${model.slice(2)}.e`;
    const em = await readFile(new URL(`../external-em/${source}`, import.meta.url));
    const linkedEm = target === model;
    let defaultDigest;
    for (const optimize of linkedEm ? [undefined, 0, 1] : [0, 1]) {
        const level = optimize === undefined ? 'default' : `O${optimize}`;
        await control(`mixed-c-${target}-${level}`, async () => {
            const compiler = createCompiler({baseURL: packageURL, timeoutMs: 120000});
            let result;
            try {
                result = await compiler.compile({language: 'em', model, runtime: 'c', target,
                    ...(optimize === undefined ? {} : {optimize}),
                    files: {[source]: em, 'mixed_c.c': mixedC}, entrypoints: [source, 'mixed_c.c']});
            } finally { compiler.dispose(); }
            const detail = {artifactSha256: sha(result.artifact)};
            if (linkedEm) {
                const optimizerStages = result.stages.filter(stage => stage.program.endsWith('/em_opt')).length;
                assert.equal(optimizerStages > 0, optimize === 1, 'optional EM optimizer stage');
                detail.optimizerStages = optimizerStages;
                if (optimize === undefined) defaultDigest = detail.artifactSha256;
                if (optimize === 0) assert.equal(detail.artifactSha256, defaultDigest, 'default matches level zero');
                const run = await runner.run({artifact: result.artifact});
                assert.equal(run.exitCode, 42, 'exit status from C calling back into EM');
                assert.equal(Buffer.from(run.stdout).toString('latin1'), mixedStdout);
                assert.equal(run.stderr.length, 0, 'guest stderr');
                detail.executed = true;
            } else if (target === 'cpm') {
                const run = await cpm.run({artifact: result.artifact});
                assert.equal(Buffer.from(run.stdout).toString('latin1'), mixedStdout.replaceAll('\n', '\r\n'));
                detail.executed = true;
            } else if (target === 'pc86') {
                assert.deepEqual([...result.artifact.subarray(510, 512)], [0x55, 0xaa]);
                if (args['--pc86-emu']) {
                    const stdout = pc86Console(result.artifact, `mixed-pc86-O${optimize}.img`);
                    assert.equal(stdout.toString('latin1'), mixedStdout.replaceAll('\n', '\n\r'));
                    detail.executed = true;
                }
            } else if (target === 'msdos86') {
                assert.ok(result.artifact.length > 0 && result.artifact.length <= 0xff00);
            }
            if (target === 'linux386' && args['--linux386-runner']) {
                const file = resolve(out, `mixed-linux386-O${optimize}.exe`);
                await writeFile(file, result.artifact, {mode: 0o755});
                const run = spawnSync(args['--linux386-runner'], [file], {encoding: 'latin1', timeout: 30000});
                assert.equal(run.status, 42, 'linux386 exit');
                assert.equal(run.stdout, mixedStdout);
                detail.executed = true;
            }
            if (args['--native-ackdir']) {
                await writeFile(resolve(nativeDir, source), em);
                await writeFile(resolve(nativeDir, 'mixed_c.c'), mixedC);
                // Bare -O and no flag are independent oracles for Wasm's explicit -O1 and -O0.
                const flags = linkedEm ? (optimize === 1 ? ['-O'] : []) : ['-O' + optimize];
                const file = `mixed-${target}-${level}.img`;
                native(['-m' + target, ...flags, '-.c', source, 'mixed_c.c', '-o', file], nativeDir);
                assert.equal(detail.artifactSha256, sha(await readFile(resolve(nativeDir, file))),
                    'Wasm and native mixed images differ');
                detail.nativeBytes = 'equal';
            }
            return detail;
        });
    }
}
await control('missing-runtime-refused', async () => {
    const compiler = createCompiler({baseURL: packageURL});
    await assert.rejects(compiler.compile({language: 'em', model: 'em44', target: 'em44',
        files: {'program.e': fixture}}), error => error.code === 'UNSUPPORTED_OPTION');
    compiler.dispose();
});
await control('ack-diagnostic-surfaces', async () => {
    // A well-formed header with invalid EM reaches ACK; its own diagnostic is returned.
    await assert.rejects(compile({'program.e': ' mes 2,4,4\n exp $main\n pro $main,0\n bogus 1\n end 0\n'}),
        error => error.code === 'COMPILE_FAILED' &&
            /program\.e, line 4: bad mnemonic/.test(error.diagnostics ?? error.message));
});
const loopModule = ' mes 2,4,4\n exp $main\n pro $main,0\n1\n bra *1\n end 0\n';
const floodModule = " mes 2,4,4\n exp $main\n exp $write\nmsg\n rom 'xxxxxxxx'\n pro $main,0\n1\n" +
    ' loc 8\n lae msg\n loc 1\n cal $write\n asp 12\n bra *1\n end 0\n';
const loop = (await compile({'loop.e': loopModule})).artifact;
const flood = (await compile({'flood.e': floodModule})).artifact;
await control('timeout-then-recovery', async () => {
    const started = Date.now();
    await assert.rejects(runner.run({artifact: loop}, {timeoutMs: 2000}), error => error.code === 'TIMEOUT');
    assert.ok(Date.now() - started < 15000, 'timeout was not prompt');
    exact(await runner.run({artifact: images[0]}));
});
await control('instruction-limit-then-recovery', async () => {
    const started = Date.now();
    await assert.rejects(runner.run({artifact: loop, instructionLimit: 1000000}, {timeoutMs: 20000}),
        error => {
            assert.equal(error.code, 'INSTRUCTION_LIMIT');
            assert.equal(error.exitCode, 152);
            assert.equal(error.instructionsExecuted, 1000000);
            assert.ok(Number.isSafeInteger(error.nextPC) && error.nextPC >= 0);
            assert.ok(Buffer.from(error.stderr).toString('latin1').endsWith(
                `instruction limit of 1000000 exceeded (1000000 executed, next EM PC ${error.nextPC})\n`));
            return true;
        });
    assert.ok(Date.now() - started < 15000, 'instruction limit did not stop the run promptly');
    exact(await runner.run({artifact: images[0]}));
});
await control('instruction-limit-boundary', async () => {
    // The fixture's exact count (minimal passing budget), derived by bisection
    // over real runs, then checked directly on both sides in Wasm and native.
    let low = 1, high = 1000000;
    exact(await runner.run({artifact: images[0], instructionLimit: high}));
    while (low < high) {
        const middle = Math.floor((low + high) / 2);
        try { exact(await runner.run({artifact: images[0], instructionLimit: middle})); high = middle; }
        catch (error) {
            if (error.code !== 'INSTRUCTION_LIMIT') throw error;
            low = middle + 1;
        }
    }
    exact(await runner.run({artifact: images[0], instructionLimit: low}));
    let nextPC;
    await assert.rejects(runner.run({artifact: images[0], instructionLimit: low - 1}), error => {
        assert.equal(error.code, 'INSTRUCTION_LIMIT');
        assert.equal(error.instructionsExecuted, low - 1);
        assert.ok(Number.isSafeInteger(error.nextPC) && error.nextPC >= 0);
        nextPC = error.nextPC;
        return true;
    });
    if (args['--native-ackdir']) {
        // Native em_int agrees on the byte-identical native image.
        const nativeRun = budget => spawnSync(resolve(args['--native-ackdir'], 'lib/ack/em_int'),
            ['-n' + budget, 'em44-O0.out'], {cwd: nativeDir, encoding: 'latin1', timeout: 30000});
        assert.equal(nativeRun(low).status, 42, 'native em_int at the exact count');
        const stopped = nativeRun(low - 1);
        assert.equal(stopped.signal, 'SIGXCPU', 'native em_int below the exact count');
        assert.ok(stopped.stderr.endsWith(`(${low - 1} executed, next EM PC ${nextPC})\n`),
            'native and Wasm stopped at different EM instructions');
    }
    const unlimited = await runner.run({artifact: images[0]});
    const generous = await runner.run({artifact: images[0], instructionLimit: 1e12});
    assert.deepEqual([generous.exitCode, generous.stdout, generous.stderr],
        [unlimited.exitCode, unlimited.stdout, unlimited.stderr]);
    return {instructionCount: low, nextPCBeforeExit: nextPC};
});
await control('line-stops', async () => {
    // Both source files execute line 1. Each LIN has code or the optimizer may drop it.
    const callerFile = 'src/unit.c';
    const calleeFile = 'lib/part: 1/unit.c';
    const linesModule = ' mes 2,4,4\n exp $main\n exp $sub\n ina srcmain\n ina srcsub\n' +
        `srcmain\n rom '${callerFile}',0\nsrcsub\n rom '${calleeFile}',0\n` +
        ' pro $main,0\n fil srcmain\n lin 1\n loc 1\n asp 4\n' +
        ' lin 2\n cal $sub\n lin 3\n loc 0\n ret 4\n end 0\n' +
        ' pro $sub,0\n fil srcsub\n lin 1\n loc 1\n asp 4\n lin 11\n loc 2\n asp 4\n ret 0\n end 0\n';
    const artifact = (await compile({'lines.e': linesModule})).artifact;
    const stop = async lineStop => {
        const result = await runner.run({artifact, lineStop});
        assert.equal(result.exitCode, result.lineStop ? null : 0);
        return result.lineStop;
    };
    const trace = [];
    for (let after = 0; ; after++) {
        const at = await stop({after, step: 'into'});
        if (!at) break;
        assert.equal(at.events, after + 1);
        assert.equal(typeof at.file, 'string');
        trace.push([at.line, at.frame]);
    }
    assert.deepEqual(trace.map(([line]) => line), [1, 2, 1, 11, 3]);
    const [mainFrame, subFrame] = [trace[0][1], trace[2][1]];
    assert.ok(subFrame < mainFrame, 'the callee frame is deeper (smaller Local Base)');
    assert.equal((await stop({after: 2, step: 'over', frame: mainFrame})).line, 3);
    assert.equal((await stop({after: 3, step: 'out', frame: subFrame})).line, 3);
    const hit = await stop({breakpoints: [11]});
    assert.deepEqual([hit.events, hit.line, hit.frame], [4, 11, subFrame]);
    assert.equal(await stop({breakpoints: [99]}), null);

    const caller = await stop({breakpoints: [1]});
    assert.deepEqual([caller.file, caller.line, caller.events, caller.frame], [callerFile, 1, 1, mainFrame]);
    assert.deepEqual(await stop({breakpoints: [{line: 1, file: callerFile}]}), caller);
    const calleeBreakpoint = {file: calleeFile, line: 1};
    const callee = await stop({breakpoints: [calleeBreakpoint]});
    assert.deepEqual([callee.file, callee.line, callee.events, callee.frame], [calleeFile, 1, 3, subFrame]);
    assert.deepEqual(await stop({after: caller.events, breakpoints: [calleeBreakpoint]}), callee);
    assert.deepEqual(await stop({breakpoints: [calleeBreakpoint, 1]}), caller);
    assert.equal(await stop({breakpoints: [{file: 'unit.c', line: 1}]}), null);
    assert.equal(await stop({breakpoints: [{file: calleeFile, line: 2}]}), null);

    const unmarked = await compile({'unknown.e': ' mes 2,4,4\n exp $main\n pro $main,0\n lin 7\n loc 0\n ret 4\n end 0\n'});
    const unknown = await runner.run({artifact: unmarked.artifact, lineStop: {breakpoints: [7]}});
    assert.equal(unknown.exitCode, null);
    assert.deepEqual([unknown.lineStop.file, unknown.lineStop.line], ['<unknown>', 7]);
    const placeholder = await runner.run({artifact: unmarked.artifact,
        lineStop: {breakpoints: [{file: '<unknown>', line: 7}]}});
    assert.equal(placeholder.lineStop, null);
    assert.equal(placeholder.exitCode, 0);
    for (const lineStop of [{step: 'over'}, {step: 'into', frame: 1}, {}, {breakpoints: [0]}, {after: -1, step: 'into'},
        {step: 'sideways'}, {unknown: 1, step: 'into'}, {breakpoints: [{file: '', line: 1}]},
        {breakpoints: [{file: 'a'.repeat(241), line: 1}]}, {breakpoints: [{file: 'a\nb', line: 1}]},
        {breakpoints: [{file: 'a\0b', line: 1}]}, {breakpoints: [{file: 'a', line: 0}]}]) {
        await assert.rejects(runner.run({artifact, lineStop}),
            error => ['INVALID_REQUEST', 'UNSUPPORTED_OPTION'].includes(error.code), JSON.stringify(lineStop));
    }
    if (args['--native-ackdir']) {
        // Native em_int reports the same stop for the byte-identical image.
        await writeFile(resolve(nativeDir, 'lines.out'), artifact);
        const native = spawnSync(resolve(args['--native-ackdir'], 'lib/ack/em_int'), ['-B11', 'lines.out'],
            {cwd: nativeDir, encoding: 'latin1', timeout: 30000});
        assert.equal(native.signal, 'SIGXCPU');
        assert.match(native.stderr, new RegExp(`line stop: event 4, instructions ${hit.instructionsExecuted}, ` +
            `line 11, frame ${hit.frame}, next EM PC ${hit.nextPC},`));
        const qualified = spawnSync(resolve(args['--native-ackdir'], 'lib/ack/em_int'),
            ['-B1:' + calleeFile, 'lines.out'], {cwd: nativeDir, encoding: 'latin1', timeout: 30000});
        assert.equal(qualified.signal, 'SIGXCPU');
        assert.ok(qualified.stderr.split(/\r?\n/).some(line => line.endsWith(
            `line stop: event ${callee.events}, instructions ${callee.instructionsExecuted}, ` +
            `line 1, frame ${callee.frame}, next EM PC ${callee.nextPC}, file ${calleeFile}`)), qualified.stderr);
    }
    // The reduced package can run the same FIL fixture without a C frontend.
    if (externalOnly) return {trace, caller, callee};
    // C compiled with lineNumbers stops on its own source lines and file.
    const compiler = createCompiler({baseURL: packageURL});
    const source = 'int square(int n)\n{\n\treturn n * n;\n}\n\nint main(void)\n{\n\treturn square(3) - 9;\n}\n';
    const request = {language: 'c', target: 'em44', files: {'lines.c': source}};
    const traces = [];
    try {
        if (args['--native-ackdir']) await writeFile(resolve(nativeDir, 'lines.c'), source);
        // The VM coalesces consecutive LIN instructions for the same source location.
        // Check the emitted C program before and after the EM optimizer.
        const expected = [8, 3];
        for (const optimize of [0, 1]) {
            const {artifact} = await compiler.compile({...request, optimize, lineNumbers: true});
            if (args['--native-ackdir']) {
                const file = `lines-c-O${optimize}.out`;
                native(['-mem44', '-O' + optimize, '-NL', 'lines.c', '-o', file], nativeDir);
                assert.equal(sha(artifact), sha(await readFile(resolve(nativeDir, file))), file);
            }
            const lines = [];
            for (let after = 0; after < expected.length; after++) {
                const {lineStop} = await runner.run({artifact, lineStop: {after, step: 'into'}});
                assert.equal(lineStop?.file, 'lines.c');
                assert.equal(lineStop.events, after + 1);
                lines.push(lineStop.line);
            }
            assert.deepEqual(lines, expected);
            const end = await runner.run({artifact, lineStop: {after: lines.length, step: 'into'}});
            assert.equal(end.lineStop, null);
            assert.equal(end.exitCode, 0);
            traces.push(lines);
        }
        const plainC = await compiler.compile(request);
        assert.equal((await runner.run({artifact: plainC.artifact, lineStop: {step: 'into'}})).lineStop, null);
        await assert.rejects(compiler.compile({language: 'em', model: 'em44', runtime: 'c', target: 'em44',
            files: {'lines.e': linesModule}, lineNumbers: true}), error => error.code === 'UNSUPPORTED_OPTION');
    } finally { compiler.dispose(); }
    return {trace, cTrace: traces[0], cTraceOptimized: traces[1], caller, callee};
});
await control('line-stop-frame-locals', async () => {
    const source = await readFile(new URL('../external-em/frame-locals.e', import.meta.url));
    const artifact = (await compile({'frame-locals.e': source})).artifact;
    const cases = [
        {line: 7, offset: -12, length: 12, hex: '????????????????????????'},
        {line: 8, offset: -12, length: 12, hex: '????????efcdab8967452301'},
        {line: 8, offset: -8, length: 8, hex: 'efcdab8967452301'},
        {line: 8, offset: -7, length: 3, hex: 'cdab89'},
        {line: 8, offset: -13, length: 4, hex: null},
    ];
    if (args['--native-ackdir']) await writeFile(resolve(nativeDir, 'frame-locals.out'), artifact);
    for (const {line, offset, length, hex} of cases) {
        const result = await runner.run({artifact, lineStop: {breakpoints: [line], locals: {offset, length}}});
        assert.equal(result.exitCode, null);
        assert.equal(result.lineStop.line, line);
        assert.deepEqual(result.lineStop.locals, {offset, length, hex});
        assert.equal(result.stderr.length, 0);
        if (args['--native-ackdir']) {
            const process = spawnSync(resolve(args['--native-ackdir'], 'lib/ack/em_int'),
                ['-B' + line, `-V${-offset}:${length}`, 'frame-locals.out'],
                {cwd: nativeDir, encoding: 'latin1', timeout: 30000});
            assert.equal(process.signal, 'SIGXCPU');
            assert.ok(process.stderr.endsWith(
                `frame locals: offset ${offset}, length ${length}, hex ${hex ?? 'unavailable'}\n`),
                process.stderr);
        }
    }
    const end = await runner.run({artifact, lineStop: {breakpoints: [99], locals: {offset: -4, length: 4}}});
    assert.equal(end.exitCode, 0);
    assert.equal(end.lineStop, null);
    for (const locals of [null, {offset: 0, length: 1}, {offset: -2, length: 3},
        {offset: -100, length: 65}, {offset: -0x100000000, length: 1}, {offset: -1.5, length: 1},
        {offset: -4, length: 0}, {offset: -4, length: 4, frame: 1}]) {
        await assert.rejects(runner.run({artifact, lineStop: {step: 'into', locals}}), {code: 'INVALID_REQUEST'});
    }
    if (args['--native-ackdir']) {
        for (const options of [['-V4:4'], ['-B8', '-V2:3'], ['-B8', '-V100:65'], ['-B8', '-V4:0'],
            ['-B8', '-V4294967296:1'], ['-B8', '-V4:4x'], ['-B8', '-V4:4', '-V8:4']]) {
            const process = spawnSync(resolve(args['--native-ackdir'], 'lib/ack/em_int'),
                [...options, 'frame-locals.out'], {cwd: nativeDir, encoding: 'latin1', timeout: 30000});
            assert.equal(process.status, 1, options.join(' '));
            assert.match(process.stderr, /bad option: -V/);
        }
    }
    return {imageSha256: sha(artifact), cases};
});
await control('cancellation', async () => {
    const controller = new AbortController();
    setTimeout(() => controller.abort(), 300);
    await assert.rejects(runner.run({artifact: loop}, {signal: controller.signal}), error => error.code === 'ABORTED');
    exact(await runner.run({artifact: images[0]}));
});
await control('output-limit', async () => {
    const started = Date.now();
    await assert.rejects(runner.run({artifact: flood, maxOutputBytes: 64}, {timeoutMs: 20000}),
        error => error.code === 'OUTPUT_LIMIT');
    assert.ok(Date.now() - started < 15000, 'output limit did not stop the run promptly');
});
await control('busy-and-disposed', async () => {
    const local = createEmRunner({baseURL: packageURL});
    const pending = local.run({artifact: loop}, {timeoutMs: 5000});
    await assert.rejects(local.run({artifact: images[0]}), error => error.code === 'BUSY');
    local.dispose();
    await assert.rejects(pending, error => error.code === 'ABORTED');
    await assert.rejects(local.run({artifact: images[0]}), error => error.code === 'DISPOSED');
});
runner.dispose();
cpm.dispose();
const failed = results.filter(result => result.status !== 'passed');
const report = {schemaVersion: 1, status: failed.length ? 'failed' : 'passed',
    fixtureSha256: sha(fixture), nativeOracle: Boolean(args['--native-ackdir']),
    linux386Runner: Boolean(args['--linux386-runner']), results};
await writeFile(resolve(out, 'external-em.json'), JSON.stringify(report, null, 1) + '\n');
for (const result of results) console.log(result.status === 'passed' ? 'PASS' : 'FAIL', result.name, result.message ?? '');
console.log(`external-em wasm: ${results.length - failed.length}/${results.length} passed`);
process.exitCode = failed.length ? 1 : 0;
