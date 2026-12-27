/* Exercise time-dependent Pascal frame replays with the packaged helper. */
const file = 'tick.p';
const source = [
    'program tick(output);',
    'uses SysUtils;',
    'procedure inspect(sample: integer);',
    'var observed: integer;',
    'begin',
    '  observed := sample;',
    '  writeln(observed:1)',
    'end;',
    'begin',
    '  inspect(SysUtils.GetTickCount64)',
    'end.'
].join('\n') + '\n';

async function expectFailure(pending, code) {
    try {
        await pending;
    } catch (error) {
        if (error.code !== code || (code === 'ABORTED' && error.name !== 'AbortError')) throw error;
        return;
    }
    throw new Error('Expected Pascal replay to reject with ' + code);
}

export async function qualifyPascalClock(baseURL, verifyNative = () => {}, runnerFactory) {
    const {createCompiler} = await import(new URL('ack.mjs', baseURL));
    const {createEmRunner} = await import(new URL('em.mjs', baseURL));
    const {makePascalDebugMap, openPascalDebugReplay} = await import(new URL('pascal-debug-map.mjs', baseURL));
    const compiler = createCompiler({baseURL});
    const runner = (runnerFactory ?? createEmRunner)({baseURL});
    try {
        const request = {language: 'pascal', target: 'em44', lineNumbers: true, optimize: 0,
            debugSymbols: true, files: {[file]: source}};
        const {artifact, debugSymbols} = await compiler.compile(request);
        const inspect = {file, line: 7};
        const map = await makePascalDebugMap(request, artifact, {inspect});
        const cases = [];
        for (const [clockMs, expected] of [[0, 0], [2147484000, -2147483296]]) {
            const session = {runner, request, artifact, map, debugSymbols, instructionLimit: 100000, clockMs};
            const previous = await openPascalDebugReplay(session);
            const {lineStop: paused} = await previous.run({breakpoints: [inspect]});
            const operation = new AbortController();
            if (clockMs === 0) {
                previous.cancel();
            } else {
                // Both signals must reach the same in-flight symbol read.
                await expectFailure(previous.readLocal(paused, 'observed', {
                    signal: operation.signal, onProgress: () => previous.cancel()
                }), 'ABORTED');
                if (operation.signal.aborted) throw new Error('Session aborted the caller’s signal');
            }
            previous.cancel();
            await expectFailure(previous.run({after: paused.events}), 'ABORTED');
            await expectFailure(previous.readLocal(paused, 'observed'), 'ABORTED');
            await expectFailure(previous.readParameter(paused, 'sample'), 'ABORTED');

            const replay = await openPascalDebugReplay(session);
            await expectFailure(replay.readLocal(paused, 'observed'), 'INVALID_DEBUG_STOP');
            const {lineStop} = await replay.run({breakpoints: [inspect]});
            if (lineStop?.events !== paused.events || lineStop.nextPC !== paused.nextPC ||
                lineStop.instructionsExecuted !== paused.instructionsExecuted || lineStop.frame !== paused.frame) {
                throw new Error('Fresh session did not reach the same Pascal stop');
            }
            if (lineStop?.file !== file || lineStop.line !== inspect.line) {
                throw new Error('Pascal clock fixture did not stop at the inspected line');
            }
            const local = await replay.readLocal(lineStop, 'observed');
            const parameter = await replay.readParameter(lineStop, 'sample');
            const result = await replay.run({after: lineStop.events, breakpoints: [inspect]});
            const stdout = new TextDecoder().decode(result.stdout);
            if (local.value !== expected || parameter.value !== expected || stdout !== expected + '\n'
                || result.exitCode !== 0 || result.stderr.length) {
                throw new Error('Unexpected Pascal tick at ' + clockMs + ' ms: ' +
                    JSON.stringify({local, parameter, stdout, exitCode: result.exitCode}));
            }
            await verifyNative(artifact, clockMs, stdout);
            cases.push({clockMs, lineStop, local, parameter, stdout,
                cancelledDuring: clockMs === 0 ? 'pause' : 'readLocal'});
        }
        return {imageSha256: debugSymbols.imageSha256, cases};
    } finally {
        compiler.dispose();
        runner.dispose();
    }
}

if (typeof process !== 'undefined' && process.versions?.node && process.argv[1]) {
    const {pathToFileURL} = await import('node:url');
    if (import.meta.url === pathToFileURL(process.argv[1]).href) {
        const {execFileSync} = await import('node:child_process');
        const {mkdtemp, rm, writeFile} = await import('node:fs/promises');
        const {tmpdir} = await import('node:os');
        const {join, resolve, sep} = await import('node:path');
        const [packageDir, sdkDir] = process.argv.slice(2);
        if (!packageDir || !sdkDir) throw new Error('Supply the Wasm package directory and native ACKDIR');
        const baseURL = pathToFileURL(resolve(packageDir) + sep);
        const interpreter = resolve(sdkDir, 'lib/ack/em_int');
        const cwd = await mkdtemp(join(tmpdir(), 'ack-pascal-debug-clock-'));
        try {
            console.log(JSON.stringify(await qualifyPascalClock(baseURL, async (artifact, clockMs, stdout) => {
                await writeFile(join(cwd, 'tick.out'), artifact);
                const observed = execFileSync(interpreter, ['-T' + clockMs, 'tick.out'], {
                    cwd, encoding: 'utf8', timeout: 30000
                });
                if (observed !== stdout) throw new Error('Native Pascal clock output differs');
            }), null, 2));
        } finally {
            await rm(cwd, {force: true, recursive: true});
        }
    }
}
