/* The same public API contract runs in Node and a real browser module worker. */

function check(condition, message) {
    if (!condition) throw new Error(message);
}

function bytes64(bytes) {
    let value = '';
    for (const byte of bytes) value += String.fromCharCode(byte);
    return btoa(value);
}

function sameBytes(left, right) {
    return left.length === right.length && left.every((byte, i) => byte === right[i]);
}

function diagnosticText(value) {
    return typeof value === 'string' ? value : JSON.stringify(value ?? '');
}

function resultRecord(result) {
    check(result.artifact instanceof Uint8Array, 'compile must return artifact bytes');
    check(result.artifact.length > 0, 'compile returned an empty artifact');
    check(result.filename === 'program.com', 'compile returned an unexpected filename');
    check(Array.isArray(result.stages) && result.stages.length > 0,
        'successful compilation did not record its stages');
    check(result.stages.every(stage => stage.exitCode === 0),
        'successful compilation contains a failed stage');
    return {
        artifactBase64: bytes64(result.artifact),
        filename: result.filename,
        diagnostics: result.diagnostics,
        stages: result.stages,
        elapsedMs: result.elapsedMs,
    };
}

async function expectRejection(action, code, name) {
    let failure;
    try {
        await action();
    } catch (error) {
        failure = error;
    }
    check(failure, `request should reject with ${code}`);
    check(failure.code === code,
        `expected ${code}, got ${failure.code}: ${failure.message}`);
    if (name) check(failure.name === name, `expected ${name}, got ${failure.name}`);
    check(!failure.artifact, 'a failed request exposed an artifact');
    return {
        name: failure.name,
        code: failure.code,
        message: failure.message,
        diagnostics: failure.diagnostics,
        stages: failure.stages,
    };
}

export async function qualify(createCompiler, cases, baseURL) {
    const compiler = createCompiler({baseURL, timeoutMs: 30000});
    const report = {cells: [], controls: []};
    let reference;
    const request = fixture => ({
        files: fixture.files,
        entrypoints: fixture.entrypoints,
        output: 'program.com',
        optimize: 0,
    });

    async function recovery(label) {
        const result = await compiler.compile(request(cases[0]));
        check(sameBytes(result.artifact, reference), `${label}: stale or changed recovery artifact`);
        report.controls.push({name: label, status: 'passed', stages: result.stages});
    }

    try {
        for (const fixture of cases) {
            for (const optimize of [0, 1]) {
                const result = await compiler.compile({...request(fixture), optimize});
                if (!reference) reference = result.artifact.slice();
                report.cells.push({id: fixture.id, optimize, ...resultRecord(result)});
            }
        }

        // A second source with the same filename catches reused C globals/FS state.
        const changed = {
            ...request(cases[0]),
            files: {'main.c': '#include <stdio.h>\nint main(void) { puts("ACK fresh instance"); return 0; }\n'},
        };
        const repeated = await compiler.compile(changed);
        check(!sameBytes(repeated.artifact, reference), 'changed source reused the previous artifact');
        report.cells.push({id: 'changed-source', optimize: 0, ...resultRecord(repeated)});
        await recovery('recovery-after-changed-source');

        const sourceBytes = new TextEncoder().encode(cases[0].files['main.c']);
        const beforeBytes = sourceBytes.slice();
        const byteResult = await compiler.compile({...request(cases[0]), files: {'main.c': sourceBytes}});
        check(sameBytes(sourceBytes, beforeBytes), 'compile changed or detached the caller source buffer');
        check(sameBytes(byteResult.artifact, reference), 'byte input changed the generated artifact');
        report.controls.push({name: 'byte-input-ownership', status: 'passed', stages: byteResult.stages});

        const occupied = compiler.compile(request(cases[0]));
        report.controls.push({name: 'busy-client', status: 'passed',
            error: await expectRejection(() => compiler.compile(request(cases[0])), 'BUSY')});
        check(sameBytes((await occupied).artifact, reference), 'busy rejection damaged the active job');

        for (const [label, source, expectedDiagnostic] of [
            ['invalid-source', 'int main(void) { this is not valid C; }\n', ''],
            ['missing-include', '#include "does-not-exist.h"\nint main(void) { return 0; }\n', 'does-not-exist.h'],
            ['unresolved-link', 'extern int missing_symbol(void);\nint main(void) { return missing_symbol(); }\n', 'missing_symbol'],
        ]) {
            const bad = await expectRejection(() => compiler.compile({
                ...request(cases[0]), files: {'main.c': source},
            }), 'COMPILE_FAILED');
            const diagnostics = diagnosticText(bad.diagnostics);
            check(diagnostics.length > 2 && diagnostics.includes(expectedDiagnostic),
                `${label}: compiler failure omitted expected diagnostics`);
            check(Array.isArray(bad.stages) && bad.stages.some(stage => stage.exitCode !== 0),
                `${label}: compiler failure omitted the failing stage`);
            report.controls.push({name: label, status: 'passed', source, error: bad});
            await recovery('recovery-after-' + label);
        }

        const early = new AbortController();
        early.abort();
        report.controls.push({name: 'already-aborted', status: 'passed',
            error: await expectRejection(() => compiler.compile(request(cases[0]),
                {signal: early.signal}), 'ABORTED', 'AbortError')});

        const active = new AbortController();
        let started = false;
        const abortStart = performance.now();
        const cancelled = await expectRejection(() => compiler.compile(request(cases[1]), {
            signal: active.signal,
            onProgress(event) {
                if (event.event === 'start') {
                    started = true;
                    active.abort();
                }
            },
        }), 'ABORTED', 'AbortError');
        check(started, 'active cancellation did not reach a compiler stage');
        check(performance.now() - abortStart < 10000, 'active cancellation was not bounded');
        report.controls.push({name: 'active-cancellation', status: 'passed', error: cancelled});
        await recovery('recovery-after-cancellation');

        const timeoutStart = performance.now();
        const timedOut = await expectRejection(() => compiler.compile(request(cases[1]),
            {timeoutMs: 1}), 'TIMEOUT', 'TimeoutError');
        check(performance.now() - timeoutStart < 10000, 'worker timeout was not bounded');
        report.controls.push({name: 'deadline', status: 'passed', error: timedOut});
        await recovery('recovery-after-timeout');

        const validation = [
            ['unsupported-optimization', {...request(cases[0]), optimize: 2}, {}, 'UNSUPPORTED_OPTION'],
            ['unsupported-target', {...request(cases[0]), target: 'linux386'}, {}, 'UNSUPPORTED_OPTION'],
            ['traversal-input', {...request(cases[0]), files: {'../main.c': 'int main(void){return 0;}'},
                entrypoints: ['../main.c']}, {}, 'INVALID_REQUEST'],
            ['missing-entrypoint', {...request(cases[0]), entrypoints: ['missing.c']}, {}, 'INVALID_REQUEST'],
            ['duplicate-entrypoint-basenames', {...request(cases[0]), files: {
                'a/main.c': cases[0].files['main.c'], 'b/main.c': 'int helper(void) { return 0; }'},
                entrypoints: ['a/main.c', 'b/main.c']}, {}, 'INVALID_REQUEST'],
            ['generated-object-collision', {...request(cases[0]), files: {
                ...cases[0].files, 'main.o': new Uint8Array([0])}}, {}, 'INVALID_REQUEST'],
            ['traversal-output', {...request(cases[0]), output: '../escape.com'}, {}, 'INVALID_REQUEST'],
            ['file-directory-collision', {...request(cases[0]), files: {
                ...cases[0].files, directory: 'file', 'directory/header.h': 'header'}}, {}, 'INVALID_REQUEST'],
            ['oversized-input', {...request(cases[0]), files: {'main.c': ' '.repeat(1024 * 1024 + 1)}},
                {}, 'INPUT_LIMIT'],
            ['too-many-files', {...request(cases[0]), files: {
                ...cases[0].files, ...Object.fromEntries(Array.from({length: 128}, (_, i) => [`f${i}.h`, '']))}},
                {}, 'INPUT_LIMIT'],
            ['invalid-signal', request(cases[0]), {signal: {aborted: false}}, 'INVALID_REQUEST'],
        ];
        for (const [label, invalid, options, code] of validation) {
            report.controls.push({name: label, status: 'passed',
                error: await expectRejection(() => compiler.compile(invalid, options), code)});
        }
        await recovery('recovery-after-invalid-requests');

        // A fresh client must not depend on another client's live virtual files.
        const independent = createCompiler({baseURL});
        try {
            const result = await independent.compile(request(cases[0]));
            check(sameBytes(result.artifact, reference), 'independent client changed artifact bytes');
            report.controls.push({name: 'independent-client', status: 'passed', stages: result.stages});
        } finally {
            independent.dispose();
        }
        report.controls.push({name: 'disposed-client', status: 'passed',
            error: await expectRejection(() => independent.compile(request(cases[0])), 'DISPOSED')});
        return report;
    } finally {
        compiler.dispose();
    }
}
