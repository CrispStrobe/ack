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

function resultRecord(result, language) {
    check(result.artifact instanceof Uint8Array, 'compile must return artifact bytes');
    check(result.artifact.length > 0, 'compile returned an empty artifact');
    check(result.filename === 'program.com', 'compile returned an unexpected filename');
    check(Array.isArray(result.stages) && result.stages.length > 0,
        'successful compilation did not record its stages');
    check(result.stages.every(stage => stage.exitCode === 0),
        'successful compilation contains a failed stage');
    check(result.language === language, 'compile returned the wrong source language');
    const frontend = {c: 'em_cemcom.ansi', pascal: 'em_pc', modula2: 'em_m2', basic: 'em_bem', fortran: 'f2c', occam: 'em_occam'}[language];
    check(result.stages.some(stage => stage.program === '/ack/lib/ack/' + frontend),
        `successful ${language} compilation omitted its frontend`);
    if (language === 'fortran') check(result.stages.some(stage => stage.program === '/ack/lib/ack/em_cemcom.ansi'),
        'Fortran compilation omitted the ACK C backend');
    return {
        language: result.language,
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
        language: failure.language,
        message: failure.message,
        diagnostics: failure.diagnostics,
        stages: failure.stages,
    };
}

export async function qualify(createCompiler, cases, baseURL) {
    const compiler = createCompiler({baseURL, timeoutMs: 30000});
    const report = {cells: [], controls: []};
    let reference;
    const references = new Map();
    const languageFixtures = new Map();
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
            if (!languageFixtures.has(fixture.language)) languageFixtures.set(fixture.language, fixture);
            for (const optimize of [0, 1]) {
                // Omitting language is intentional: the normal calls exercise
                // inference from explicit entrypoints for every supported suffix.
                const result = await compiler.compile({...request(fixture), optimize});
                if (!reference) reference = result.artifact.slice();
                if (optimize === 0) references.set(fixture.id, result.artifact.slice());
                report.cells.push({id: fixture.id, optimize, ...resultRecord(result, fixture.language)});
            }
        }

        // A second source with the same filename catches reused C globals/FS state.
        const changed = {
            ...request(cases[0]),
            files: {'main.c': '#include <stdio.h>\nint main(void) { puts("ACK fresh instance"); return 0; }\n'},
        };
        const repeated = await compiler.compile(changed);
        check(!sameBytes(repeated.artifact, reference), 'changed source reused the previous artifact');
        report.cells.push({id: 'changed-source', optimize: 0, ...resultRecord(repeated, 'c')});
        await recovery('recovery-after-changed-source');

        const sourceBytes = new TextEncoder().encode(cases[0].files['main.c']);
        const beforeBytes = sourceBytes.slice();
        const byteResult = await compiler.compile({...request(cases[0]), files: {'main.c': sourceBytes}});
        check(sameBytes(sourceBytes, beforeBytes), 'compile changed or detached the caller source buffer');
        check(sameBytes(byteResult.artifact, reference), 'byte input changed the generated artifact');
        report.controls.push({name: 'byte-input-ownership', status: 'passed', stages: byteResult.stages});

        // Node Buffer.slice aliases caller storage. The API accepts Buffer as
        // Uint8Array, and normalization must snapshot it before worker startup
        // yields. Exercise equivalent aliasing subclasses in browser hosts.
        class AliasingBytes extends Uint8Array {
            slice(start, end) { return this.subarray(start, end); }
        }
        const aliased = typeof Buffer === 'function'
            ? Buffer.from(beforeBytes) : new AliasingBytes(beforeBytes);
        const snapshotted = compiler.compile({...request(cases[0]), files: {'main.c': aliased}});
        aliased.fill(0);
        const snapshotResult = await snapshotted;
        check(sameBytes(snapshotResult.artifact, reference), 'caller mutation changed snapshotted source bytes');
        check(aliased.length === beforeBytes.length, 'compiler detached caller source bytes');
        report.controls.push({name: 'aliasing-byte-source-snapshot', status: 'passed',
            inputType: typeof Buffer === 'function' ? 'Node Buffer' : 'Uint8Array subclass',
            stages: snapshotResult.stages});

        class IteratingBytes extends Uint8Array {
            [Symbol.iterator]() { throw new Error('caller source iterator must not run'); }
        }
        const iteratorSource = new IteratingBytes(beforeBytes);
        const iteratorCompile = compiler.compile({...request(cases[0]), files: {'main.c': iteratorSource}});
        iteratorSource.fill(0);
        const iteratorResult = await iteratorCompile;
        check(sameBytes(iteratorResult.artifact, reference), 'typed-array copy used a caller iterator or retained caller storage');
        report.controls.push({name: 'byte-source-iterator-isolation', status: 'passed', stages: iteratorResult.stages});

        const safePath = 'src/-headers/main-test.c';
        const safePathsResult = await compiler.compile({files: {
            [safePath]: '#include "-value.h"\n#include "../../-root.h"\n' +
                '#if VALUE != 2 || ROOT != 1\n#error bad header\n#endif\n' + cases[0].files['main.c'],
            'src/-headers/-value.h': '#define VALUE 2\n', '-root.h': '#define ROOT 1\n',
        }});
        check(sameBytes(safePathsResult.artifact, reference), 'safe hyphen paths or include filenames changed the artifact');
        report.controls.push({name: 'safe-hyphen-source-and-includes', status: 'passed', stages: safePathsResult.stages});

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

        // Each language keeps its native-checked reference while testing both
        // forms of source selection and recovery from frontend failure/cancel.
        for (const [language, fixture] of languageFixtures) {
            const expected = references.get(fixture.id);
            const sameLanguage = async (label, candidate) => {
                const result = await compiler.compile(candidate);
                resultRecord(result, language);
                check(sameBytes(result.artifact, expected), `${label}: changed artifact bytes`);
                report.controls.push({name: label, language, status: 'passed', stages: result.stages});
            };
            await sameLanguage(language + '-explicit-language', {...request(fixture), language});
            const automatic = {...request(fixture)};
            delete automatic.entrypoints;
            await sameLanguage(language + '-automatic-entrypoints', automatic);
            const foreign = language === 'c' ? 'unused.p' : 'unused.c';
            await sameLanguage(language + '-selected-language-entrypoints', {
                ...automatic, language, files: {...fixture.files, [foreign]: 'deliberately invalid unused source'},
            });
            if (language === 'c') continue;

            const frontend = {pascal: 'em_pc', modula2: 'em_m2', basic: 'em_bem', fortran: 'f2c', occam: 'em_occam'}[language];
            const invalidSources = {
                pascal: 'program broken(output); begin writeln( end.\n',
                modula2: 'MODULE broken; BEGIN this is invalid END broken.\n',
                basic: '10 THIS IS NOT BASIC\n20 END\n',
                fortran: '      PROGRAM BAD\n      X = @\n      END\n',
                occam: 'THIS IS NOT OCCAM\n',
            };
            const invalid = await expectRejection(() => compiler.compile({
                ...request(fixture), files: {[fixture.entrypoints[0]]: invalidSources[language]},
            }), 'COMPILE_FAILED');
            check(diagnosticText(invalid.diagnostics).length > 2,
                `${language}: invalid source omitted diagnostics`);
            check(invalid.language === language, `${language}: compiler error omitted its language`);
            check(invalid.stages.some(stage => stage.program === '/ack/lib/ack/' + frontend && stage.exitCode !== 0),
                `${language}: invalid source omitted its failing frontend`);
            report.controls.push({name: language + '-invalid-source', language, status: 'passed', error: invalid});
            await sameLanguage(language + '-recovery-after-invalid-source', request(fixture));

            const controller = new AbortController();
            let frontendStarted = false;
            const began = performance.now();
            const cancelled = await expectRejection(() => compiler.compile(request(fixture), {
                signal: controller.signal,
                onProgress(event) {
                    if (event.event === 'start' && event.stage === '/ack/lib/ack/' + frontend) {
                        frontendStarted = true;
                        controller.abort();
                    }
                },
            }), 'ABORTED', 'AbortError');
            check(frontendStarted, `${language}: cancellation did not reach its frontend`);
            check(performance.now() - began < 10000, `${language}: cancellation was not bounded`);
            report.controls.push({name: language + '-active-cancellation', language,
                status: 'passed', error: cancelled});
            await sameLanguage(language + '-recovery-after-cancellation', request(fixture));
        }

        const modules = cases.find(fixture => fixture.id === 'modula2-multiple');
        check(modules, 'required Modula-2 module/definition fixture is missing');
        const moduleRequest = request(modules);
        delete moduleRequest.entrypoints;
        const moduleResult = await compiler.compile(moduleRequest);
        resultRecord(moduleResult, 'modula2');
        check(sameBytes(moduleResult.artifact, references.get(modules.id)),
            'automatic Modula-2 entrypoints changed module linking');
        check(moduleResult.stages.filter(stage => stage.program === '/ack/lib/ack/em_m2').length === 2,
            'the definition module must be read as an import, not compiled as an entrypoint');
        report.controls.push({name: 'modula2-definition-import', language: 'modula2',
            status: 'passed', stages: moduleResult.stages});

        const pascalAlias = cases.find(fixture => fixture.id === 'pascal-sets');
        const aliasRequest = request(pascalAlias);
        delete aliasRequest.entrypoints;
        const aliasResult = await compiler.compile(aliasRequest);
        resultRecord(aliasResult, 'pascal');
        check(sameBytes(aliasResult.artifact, references.get(pascalAlias.id)),
            'automatic .pas selection changed its native-checked artifact');
        report.controls.push({name: 'pascal-pas-suffix-inference', language: 'pascal',
            status: 'passed', stages: aliasResult.stages});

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
            ['unsupported-language', {...request(cases[0]), language: 'cobol'}, {}, 'UNSUPPORTED_OPTION'],
            ['mismatched-language', {...request(cases[0]), language: 'pascal'}, {}, 'INVALID_REQUEST'],
            ['mixed-language-entrypoints', {files: {'main.c': cases[0].files['main.c'],
                'unit.p': 'program unit; begin end.'}, entrypoints: ['main.c', 'unit.p']}, {}, 'INVALID_REQUEST'],
            ['mixed-language-inference', {files: {'main.c': cases[0].files['main.c'],
                'unit.p': 'program unit; begin end.'}}, {}, 'INVALID_REQUEST'],
            ['definition-entrypoint', {files: {'Values.def': modules.files['Values.def']},
                entrypoints: ['Values.def']}, {}, 'INVALID_REQUEST'],
            ['pascal-alias-basename-collision', {files: {'main.p': 'program main; begin end.',
                'main.pas': 'program main; begin end.'}, entrypoints: ['main.p', 'main.pas']}, {}, 'INVALID_REQUEST'],
            ['unsupported-optimization', {...request(cases[0]), optimize: 2}, {}, 'UNSUPPORTED_OPTION'],
            ['unsupported-target', {...request(cases[0]), target: 'unavailable'}, {}, 'UNSUPPORTED_TARGET'],
            ['traversal-input', {...request(cases[0]), files: {'../main.c': 'int main(void){return 0;}'},
                entrypoints: ['../main.c']}, {}, 'INVALID_REQUEST'],
            ['missing-entrypoint', {...request(cases[0]), entrypoints: ['missing.c']}, {}, 'INVALID_REQUEST'],
            ['driver-option-source', {files: {'-main.c': cases[0].files['main.c']}}, {}, 'INVALID_REQUEST'],
            ['driver-option-directory', {files: {'-sources/main.c': cases[0].files['main.c']}}, {}, 'INVALID_REQUEST'],
            ['linker-option-basename', {files: {'src/-main.c': cases[0].files['main.c']},
                entrypoints: ['src/-main.c']}, {}, 'INVALID_REQUEST'],
            ['duplicate-entrypoint-basenames', {...request(cases[0]), files: {
                'a/main.c': cases[0].files['main.c'], 'b/main.c': 'int helper(void) { return 0; }'},
                entrypoints: ['a/main.c', 'b/main.c']}, {}, 'INVALID_REQUEST'],
            ['generated-object-collision', {...request(cases[0]), files: {
                ...cases[0].files, 'main.o': new Uint8Array([0])}}, {}, 'INVALID_REQUEST'],
            ['generated-object-directory-collision', {...request(cases[0]), files: {
                ...cases[0].files, 'main.o/header.h': 'header'}}, {}, 'INVALID_REQUEST'],
            ['output-directory-collision', {...request(cases[0]), files: {
                ...cases[0].files, 'program.com/input.h': 'header'}}, {}, 'INVALID_REQUEST'],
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
