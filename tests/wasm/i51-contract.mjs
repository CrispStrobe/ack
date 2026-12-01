/* Expected-positive compatibility checks, shared unchanged by Node and browsers.
 * Every image is compared with independently produced native bytes. A compiler
 * rejection, including a matching native rejection, never qualifies a cell. */
const FRONTENDS = {c: 'em_cemcom.ansi', pascal: 'em_pc', modula2: 'em_m2', basic: 'em_bem'};
const check = (condition, message) => { if (!condition) throw new Error(message); };
const decode64 = value => Uint8Array.from(atob(value), character => character.charCodeAt(0));
const encode64 = bytes => {
    let value = '';
    for (const byte of bytes) value += String.fromCharCode(byte);
    return btoa(value);
};
const failure = error => ({name: error.name, code: error.code, message: error.message,
    diagnostics: error.diagnostics, stages: error.stages});

export function assertImage(result, expected, detail) {
    check(result?.success === true, 'expected a successful compilation: ' + JSON.stringify(result));
    check(result.toolchain === 'ack' && result.platform === expected.request.platform &&
        result.language === expected.request.language, 'wrong compiler/target/language identity');
    check(result.filename === expected.filename && result.exitCode === 0, 'wrong output filename/status');
    check(Number.isInteger(result.bytes) && result.bytes > 0 && result.bytes <= detail.maxArtifactBytes,
        'invalid artifact byte count');
    check(typeof result.base64 === 'string', 'missing artifact base64');
    const bytes = decode64(result.base64);
    check(bytes.length === result.bytes && encode64(bytes) === result.base64, 'noncanonical artifact base64/length');
    check(result.base64 === expected.artifactBase64, 'artifact differs from the native byte oracle');
    check(typeof result.hex === 'string' && result.hex === (expected.filename.endsWith('.ihx')
        ? new TextDecoder('utf-8', {fatal: true}).decode(bytes) : ''), 'incorrect hex/binary response');
    check(Array.isArray(result.errors) && result.errors.length === 0, 'successful compile returned errors');
    check(typeof result.log === 'string' && typeof result.diagnostics === 'string' &&
        result.log === result.diagnostics && new TextEncoder().encode(result.log).length <= 65536,
        'missing or unbounded compiler diagnostics');
    check(Number.isFinite(result.elapsedMs) && result.elapsedMs >= 0, 'missing elapsed time');
    check(Array.isArray(result.stages) && result.stages.length > 0 &&
        result.stages.every(stage => stage.exitCode === 0 && detail.stages.includes(stage.program)),
        'missing, failed or unexpected compiler stage');
    check(result.stages.some(stage => stage.program === '/ack/lib/ack/' + FRONTENDS[result.language]),
        'selected frontend was not invoked');
    return {oracleId: expected.id, artifactBase64: result.base64, bytes: result.bytes, filename: result.filename,
        diagnostics: result.diagnostics, stages: result.stages, elapsedMs: result.elapsedMs};
}

function assertFailure(result, code) {
    check(result?.success === false && result.code === code, 'wrong structured failure: ' + JSON.stringify(result));
    check(result.bytes === 0 && result.base64 === '' && result.hex === '', 'failure exposed an artifact');
    check(typeof result.name === 'string' && typeof result.log === 'string' &&
        typeof result.diagnostics === 'string', 'failure omitted its identity/diagnostics');
    check(Array.isArray(result.errors) && result.errors.length > 0 && result.errors.every(error =>
        Number.isInteger(error.line) && error.line >= 0 && typeof error.message === 'string' && error.message.length),
        'failure omitted structured errors');
    check(Array.isArray(result.stages), 'failure omitted stage records');
    return {code: result.code, name: result.name, errors: result.errors, diagnostics: result.diagnostics,
        exitCode: result.exitCode, stages: result.stages};
}

async function rejected(action, code, name) {
    let error;
    try { await action(); } catch (caught) { error = caught; }
    check(error && error.code === code && (!name || error.name === name),
        'expected rejection ' + code + ', received ' + JSON.stringify(error ? failure(error) : null));
    return failure(error);
}

function requestFor(cell) {
    const request = {...cell.request};
    if (cell.undefinedDefine) request.defines = {...request.defines, UNDEFINED: undefined};
    if (cell.nullPrototypeDefines) request.defines = Object.assign(Object.create(null), request.defines);
    return request;
}

async function within(work, milliseconds, message) {
    let timer;
    try {
        return await Promise.race([work, new Promise((resolve, reject) => {
            timer = setTimeout(() => reject(new Error(message)), milliseconds);
        })]);
    } finally { clearTimeout(timer); }
}

/** Use a real held HTTP response, not a mocked fetch or compiler stage. */
export async function checkHeldManifest(compileOnce, request, origin, id, mode) {
    const held = new URL('/held-manifest/' + id + '/', origin).href;
    const state = async operation => {
        const controller = new AbortController();
        const timer = setTimeout(() => controller.abort(), 2000);
        try {
            const response = await fetch(new URL(operation, held), {signal: controller.signal});
            check(response.ok, 'held-manifest control endpoint failed');
            return await response.json();
        } finally { clearTimeout(timer); }
    };
    const poll = async predicate => {
        const end = performance.now() + 2000;
        do {
            const value = await state('state');
            if (predicate(value)) return value;
            await new Promise(resolve => setTimeout(resolve, 20));
        } while (performance.now() < end);
        throw new Error('held manifest did not reach the required network state');
    };
    const controller = new AbortController();
    if (mode === 'already-aborted') controller.abort();
    const work = compileOnce(request, {baseURL: held, timeoutMs: mode === 'deadline' ? 1000 : 5000,
        signal: controller.signal}).then(result => ({result}), error => ({error}));
    try {
        if (mode !== 'already-aborted') await poll(value => value.requests === 1);
        const begin = performance.now();
        if (mode === 'active') controller.abort();
        const result = await within(work, mode === 'deadline' ? 3000 : 1500,
            'one-shot initialization did not settle while the manifest response was held');
        const code = mode === 'deadline' ? 'TIMEOUT' : 'ABORTED';
        const name = mode === 'deadline' ? 'TimeoutError' : 'AbortError';
        check(result.error?.code === code && result.error?.name === name,
            'wrong one-shot initialization rejection: ' + JSON.stringify(result));
        const observed = mode === 'already-aborted' ? await state('state') : await poll(value => value.closed === 1);
        check(!observed.released && !observed.expired && observed.requests === (mode === 'already-aborted' ? 0 : 1),
            'initialization fetched an already-cancelled manifest or waited for its release');
        return {error: failure(result.error), network: observed, elapsedAfterCancellationMs: performance.now() - begin};
    } finally {
        controller.abort();
        await state('release');
        // Also let a defective implementation finish after release, so a failed
        // control cannot leave its manifest load running into the next test.
        await within(work, 2000, 'held-manifest cleanup timed out').catch(() => {});
    }
}

export async function qualifyI51(createCompiler, compileOnce, input, baseURL, manifestOrigin, checkpoint = async () => {}) {
    const report = {schemaVersion: 1, status: 'running', cells: [], controls: [], expectedWorkers: 0,
        scope: 'Compatibility API success, native byte identity and bounded failure/lifecycle behavior; CPU execution is a separate gate.'};
    const compiler = await createCompiler({baseURL, timeoutMs: input.timeoutMs});
    const record = async (group, id, action) => {
        const row = {id, status: 'failed'};
        try { Object.assign(row, await action(), {status: 'passed'}); }
        catch (error) { row.error = failure(error); }
        report[group].push(row);
        await checkpoint(report, row);
        return row;
    };
    const control = (id, action) => record('controls', id, action);
    const startedCompile = (client, request, options) => {
        report.expectedWorkers++;
        return client.compile(request, options);
    };
    const base = input.cells.find(cell => cell.kind === 'matrix' && cell.request.platform === 'mcs51' &&
        cell.request.language === 'c' && cell.request.optimize === 0);
    check(base, 'missing independently checked recovery fixture');
    const detailFor = cell => input.capabilities.targetDetails[cell.request.platform];
    const recover = (name, client = compiler) => control(name, async () =>
        assertImage(await startedCompile(client, requestFor(base)), base, detailFor(base)));
    try {
        check(typeof compileOnce === 'function', 'compatibility one-shot compile export is missing');
        await control('advertised-compatibility-targets', async () => {
            check(Array.isArray(compiler.platforms) && input.targets.every(target => compiler.platforms.includes(target)),
                'original compatibility target omitted');
            check(Array.isArray(compiler.languages) && input.languages.every(language => compiler.languages.includes(language)),
                'original compatibility language omitted');
            check(compiler.manifest?.schemaVersion === 1 &&
                JSON.stringify(compiler.manifest.capabilities) === JSON.stringify(input.capabilities) &&
                JSON.stringify(compiler.manifest.source) === JSON.stringify(input.manifestSource),
                'adapter did not use the canonical manifest');
            for (const target of input.targets) await compiler.preload(target);
            return {platforms: compiler.platforms, languages: compiler.languages};
        });
        for (const cell of input.cells) {
            await record('cells', cell.id, async () => ({kind: cell.kind, target: cell.request.platform,
                language: cell.request.language, optimize: cell.request.optimize,
                ...assertImage(await startedCompile(compiler, requestFor(cell)), cell, detailFor(cell))}));
        }
        await control('legacy-default-options', async () => {
            const expected = input.cells.find(cell => cell.kind === 'matrix' && cell.request.platform === 'stc12' &&
                cell.request.language === 'c' && cell.request.optimize === 1);
            check(expected, 'missing native default-options oracle');
            return assertImage(await startedCompile(compiler, {source: expected.request.source}), expected, detailFor(expected));
        });
        await control('boolean-optimization', async () => assertImage(await startedCompile(compiler,
            {...requestFor(base), optimize: false}), base, detailFor(base)));
        await control('source-byte-snapshot', async () => {
            const bytes = new TextEncoder().encode(base.request.source);
            const length = bytes.length;
            const work = startedCompile(compiler, {...requestFor(base), source: bytes});
            bytes.fill(0);
            const result = await work;
            check(bytes.length === length && bytes.every(byte => byte === 0), 'caller source bytes were detached or changed');
            return assertImage(result, base, detailFor(base));
        });
        await control('define-snapshot', async () => {
            const expected = input.cells.find(cell => cell.kind === 'defines' && cell.request.platform === 'mcs51' &&
                cell.request.optimize === 0 && cell.request.defines.VALUE === 37);
            check(expected, 'missing native define-snapshot oracle');
            const request = requestFor(expected);
            const work = startedCompile(compiler, request);
            request.defines.VALUE = 99;
            request.defines.LABEL = '"changed"';
            return assertImage(await work, expected, detailFor(expected));
        });
        await control('one-shot-source-snapshot', async () => {
            const source = new TextEncoder().encode(base.request.source);
            report.expectedWorkers++;
            const work = compileOnce({...requestFor(base), source}, {baseURL, timeoutMs: input.timeoutMs});
            source.fill(0);
            return assertImage(await work, base, detailFor(base));
        });
        await control('one-shot-define-snapshot', async () => {
            const expected = input.cells.find(cell => cell.kind === 'defines' && cell.request.platform === 'mcs51' &&
                cell.request.optimize === 0 && cell.request.defines.VALUE === 37);
            check(expected, 'missing native one-shot define oracle');
            const request = requestFor(expected);
            report.expectedWorkers++;
            const work = compileOnce(request, {baseURL, timeoutMs: input.timeoutMs});
            request.defines.VALUE = 99;
            request.defines.LABEL = '"changed"';
            return assertImage(await work, expected, detailFor(expected));
        });
        await control('one-shot-malformed-defines', async () => {
            const request = {...requestFor(base), defines: {VALUE: {}}};
            const work = compileOnce(request, {baseURL, timeoutMs: input.timeoutMs});
            request.defines.VALUE = 37;
            return assertFailure(await work, 'INVALID_REQUEST');
        });
        await control('one-shot-accessor-define', async () => {
            let calls = 0;
            const defines = Object.defineProperty({}, 'VALUE', {enumerable: true, get() { calls++; return 37; }});
            const valueAccessor = assertFailure(await compileOnce({...requestFor(base), defines},
                {baseURL, timeoutMs: input.timeoutMs}), 'INVALID_REQUEST');
            check(calls === 0, 'one-shot snapshot invoked an invalid define getter');
            let requestCalls = 0;
            const request = Object.defineProperty(requestFor(base), 'defines', {get() {
                requestCalls++;
                throw new Error('request-level defines getter failed');
            }});
            const requestAccessor = assertFailure(await compileOnce(request,
                {baseURL, timeoutMs: input.timeoutMs}), 'HOST_ERROR');
            check(requestCalls === 1 && requestAccessor.name === 'Error' &&
                requestAccessor.diagnostics === 'request-level defines getter failed' &&
                !requestAccessor.stages.length, 'throwing request getter lost its structured failure');
            return {valueAccessor, requestAccessor, getterCalls: calls, requestGetterCalls: requestCalls};
        });
        for (const [id, mode] of [['one-shot-already-aborted', 'already-aborted'],
            ['one-shot-manifest-cancellation', 'active'], ['one-shot-manifest-deadline', 'deadline']]) {
            await control(id, () => checkHeldManifest(compileOnce, requestFor(base), manifestOrigin, id, mode));
        }
        await control('one-shot-recovery', async () => {
            report.expectedWorkers++;
            return assertImage(await compileOnce(requestFor(base), {baseURL, timeoutMs: input.timeoutMs}), base, detailFor(base));
        });
        await control('wrong-native-oracle', async () => {
            const result = await startedCompile(compiler, requestFor(base));
            assertImage(result, base, detailFor(base));
            const altered = decode64(base.artifactBase64);
            altered[0] ^= 1;
            let message;
            try { assertImage(result, {...base, artifactBase64: encode64(altered)}, detailFor(base)); }
            catch (error) { message = error.message; }
            check(message === 'artifact differs from the native byte oracle', 'wrong native oracle was not rejected by byte comparison');
            return {message, changedByte: 0};
        });
        await control('invalid-source', async () => {
            const result = await startedCompile(compiler, input.invalidSource.request);
            const details = assertFailure(result, 'COMPILE_FAILED');
            check(result.name === 'CompileError' && result.exitCode === input.invalidSource.exitCode,
                'invalid source returned the wrong compiler status');
            check(result.stages.some(stage => stage.exitCode !== 0) && result.errors.some(error => error.line > 0),
                'invalid source lacks a failed stage and located diagnostic');
            return details;
        });
        await recover('recovery-after-source-error');
        const validation = [
            ['defines-array', [], 'INVALID_REQUEST'],
            ['defines-foreign-prototype', new Date(), 'INVALID_REQUEST'],
            ['define-name-invalid', {'BAD-NAME': '1'}, 'INVALID_REQUEST'],
            ['define-name-option', {'VALUE=1': '2'}, 'INVALID_REQUEST'],
            ['define-name-too-long', {['A'.repeat(65)]: '1'}, 'INVALID_REQUEST'],
            ['define-object', {VALUE: {}}, 'INVALID_REQUEST'],
            ['define-array', {VALUE: []}, 'INVALID_REQUEST'],
            ['define-function', {VALUE() {}}, 'INVALID_REQUEST'],
            ['define-symbol', {VALUE: Symbol('value')}, 'INVALID_REQUEST'],
            ['define-bigint', {VALUE: 1n}, 'INVALID_REQUEST'],
            ['define-nan', {VALUE: NaN}, 'INVALID_REQUEST'],
            ['define-infinity', {VALUE: Infinity}, 'INVALID_REQUEST'],
            ['define-newline', {VALUE: '1\n-DINJECTED'}, 'INVALID_REQUEST'],
            ['define-tab', {VALUE: '1\t2'}, 'INVALID_REQUEST'],
            ['define-del', {VALUE: '\u007f'}, 'INVALID_REQUEST'],
            ['define-non-ascii', {VALUE: '\u00e9'}, 'INVALID_REQUEST'],
            ['define-value-too-long', {VALUE: '1'.repeat(257)}, 'INPUT_LIMIT'],
            ['define-count-limit', Object.fromEntries(Array.from({length: 65}, (_, n) => ['D' + n, 1])), 'INPUT_LIMIT'],
            ['define-total-limit', Object.fromEntries(Array.from({length: 64}, (_, n) =>
                ['D' + String(n).padStart(2, '0') + 'X'.repeat(61), '1'.repeat(256)])), 'INPUT_LIMIT'],
        ];
        for (const [id, defines, code] of validation) {
            await control(id, async () => {
                let progress = false;
                const result = await compiler.compile({...requestFor(base), defines}, {onProgress() { progress = true; }});
                const error = assertFailure(result, code);
                check(!progress && !result.stages.length, 'malformed defines reached a compiler stage');
                return error;
            });
        }
        await recover('recovery-after-invalid-defines');
        await control('already-aborted', async () => {
            const controller = new AbortController(); controller.abort();
            return {error: await rejected(() => compiler.compile(requestFor(base), {signal: controller.signal}),
                'ABORTED', 'AbortError')};
        });
        await control('active-cancellation', async () => {
            const controller = new AbortController(); let started = false;
            const begin = performance.now();
            const error = await rejected(() => startedCompile(compiler, requestFor(base), {
                signal: controller.signal, onProgress(event) {
                    if (event.event === 'start') { started = true; controller.abort(); }
                },
            }), 'ABORTED', 'AbortError');
            check(started && performance.now() - begin < 10000, 'active cancellation was not observed and bounded');
            return {error, reachedStage: started};
        });
        await recover('recovery-after-cancellation');
        await control('busy-client', async () => {
            const controller = new AbortController();
            const active = startedCompile(compiler, requestFor(base), {signal: controller.signal});
            const settled = active.then(() => ({resolved: true}), error => ({error}));
            let error;
            try { error = await rejected(() => compiler.compile(requestFor(base)), 'BUSY'); }
            finally { controller.abort(); }
            const cancelled = await settled;
            check(cancelled.error?.code === 'ABORTED', 'busy control failed to cancel its first worker');
            return {error};
        });
        await recover('recovery-after-busy');
        await control('deadline', async () => {
            const begin = performance.now();
            const error = await rejected(() => startedCompile(compiler, requestFor(base), {timeoutMs: 1}),
                'TIMEOUT', 'TimeoutError');
            check(performance.now() - begin < 10000, 'worker timeout was not bounded');
            return {error};
        });
        await recover('recovery-after-timeout');
        const disposable = await createCompiler({baseURL, timeoutMs: input.timeoutMs});
        try {
            await control('dispose-active-worker', async () => {
                let started = false;
                const error = await rejected(() => startedCompile(disposable, requestFor(base), {onProgress(event) {
                    if (event.event === 'start') { started = true; disposable.dispose(); }
                }}), 'ABORTED', 'AbortError');
                check(started, 'disposal did not reach an active compiler stage');
                return {error, reachedStage: started};
            });
            disposable.dispose();
            await control('disposed-client', async () => ({error: await rejected(() =>
                disposable.compile(requestFor(base)), 'DISPOSED')}));
        } finally { disposable.dispose(); }
        const fresh = await createCompiler({baseURL, timeoutMs: input.timeoutMs});
        try { await recover('independent-client-after-dispose', fresh); }
        finally { fresh.dispose(); }
        report.status = report.cells.length === input.cells.length && report.cells.every(row => row.status === 'passed') &&
            report.controls.every(row => row.status === 'passed') ? 'passed' : 'failed';
        return report;
    } finally { compiler.dispose(); }
}
