/* Replay independently expected EM values through the public runner.
 * Shared by Node and Chromium/Firefox/WebKit; EM24 stays an explicit API refusal.
 * Node entry: node em64-values.mjs PACKAGE CASES_JSON OUTPUT_JSON
 */
const requireValue = (condition, message) => { if (!condition) throw new Error(message); };
const hex = bytes => Array.from(bytes, byte => byte.toString(16).padStart(2, '0')).join('');
const unbase64 = text => Uint8Array.from(atob(text), character => character.charCodeAt(0));
const sha256 = async bytes => hex(new Uint8Array(await crypto.subtle.digest('SHA-256', bytes)));
const canonical = value => JSON.stringify(value, (key, item) => item && typeof item === 'object'
    && !Array.isArray(item) ? Object.fromEntries(Object.entries(item).sort(([a], [b]) => a.localeCompare(b))) : item);

export function checkEm64Result(fixture, result, packageIdentity, expectedFiles = {}) {
    requireValue(result && Number.isInteger(result.exitCode), 'runner returned no integer exit status');
    requireValue(result.exitCode === fixture.expectStatus, fixture.name + ': wrong exit status');
    requireValue(result.stdout instanceof Uint8Array && result.stderr instanceof Uint8Array,
        fixture.name + ': output is not byte arrays');
    requireValue(hex(result.stdout) === fixture.expectStdoutHex, fixture.name + ': wrong stdout');
    requireValue(fixture.expectStderrEmpty ? result.stderr.length === 0 : result.stderr.length > 0,
        fixture.name + ': wrong diagnostic presence');
    if (fixture.expectStderrIncludes !== undefined) {
        requireValue(new TextDecoder().decode(result.stderr).includes(fixture.expectStderrIncludes),
            fixture.name + ': wrong diagnostic');
    }
    requireValue(result.model === fixture.model && result.target === fixture.model,
        fixture.name + ': wrong EM data model');
    requireValue(result.manifestSha256 === packageIdentity.manifestSha256
        && canonical(result.source) === canonical(packageIdentity.source)
        && canonical(result.runner) === canonical(packageIdentity.runner),
        fixture.name + ': wrong package/source/runner identity');
    requireValue(result.files && canonical(Object.fromEntries(Object.entries(result.files).map(
        ([name, bytes]) => [name, hex(bytes)]))) === canonical(expectedFiles),
        fixture.name + ': wrong returned files or state leaked across runs');
}

export async function qualifyEm64(createEmRunner, payload, baseURL) {
    const report = {schemaVersion: 1, status: 'failed', scope: 'EM22/EM44 public Wasm runner; EM24 API refusals',
        package: payload.package, cases: [], controls: []};
    let runner;
    try {
        requireValue(Array.isArray(payload.cases) && payload.cases.length > 0, 'missing runtime cases');
        const names = new Set();
        for (const fixture of payload.cases) {
            requireValue(typeof fixture.name === 'string' && !names.has(fixture.name), 'duplicate/invalid case name');
            names.add(fixture.name);
            requireValue(['em22', 'em24', 'em44'].includes(fixture.model)
                && Number.isInteger(fixture.expectStatus) && /^[0-9a-f]*$/.test(fixture.expectStdoutHex)
                && fixture.expectStdoutHex.length % 2 === 0 && typeof fixture.expectStderrEmpty === 'boolean',
                'invalid fixture expectations: ' + fixture.name);
            fixture.artifact = unbase64(fixture.artifactBase64);
            requireValue(await sha256(fixture.artifact) === fixture.artifactSha256,
                'image changed: ' + fixture.name);
            const bytes = fixture.artifact;
            requireValue(bytes.length >= 16 && bytes[0] === 0xad && bytes[1] === 0x0e
                && fixture.model === `em${bytes[8] | bytes[9] << 8}${bytes[10] | bytes[11] << 8}`,
                'image/model mismatch: ' + fixture.name);
        }
        runner = createEmRunner({baseURL, timeoutMs: 20000});
        const run = (fixture, files = {}) => runner.run({artifact: fixture.artifact, files,
            instructionLimit: 10000000, maxOutputBytes: 65536});
        let lastGood, lastGoodResult, lastTrap;
        for (const fixture of payload.cases) {
            const record = {name: fixture.name, model: fixture.model,
                artifactSha256: fixture.artifactSha256, status: 'failed'};
            report.cases.push(record);
            try {
                if (fixture.model === 'em24') {
                    let rejection;
                    try { await run(fixture); } catch (error) { rejection = error; }
                    requireValue(rejection?.code === 'UNSUPPORTED_OPTION', 'EM24 was not explicitly refused');
                    record.status = 'refused-as-required';
                    record.executed = false;
                    record.code = rejection.code;
                    record.message = rejection.message;
                    continue;
                }
                const result = await run(fixture);
                record.exitCode = result.exitCode;
                record.stdoutHex = hex(result.stdout);
                record.stderrHex = hex(result.stderr);
                record.messagesHex = hex(result.messages ?? new Uint8Array());
                record.runner = result.runner;
                record.manifestSha256 = result.manifestSha256;
                record.executed = true;
                checkEm64Result(fixture, result, payload.package);
                record.status = 'passed';
                if (fixture.expectStatus === 0 && fixture.expectStderrEmpty) {
                    lastGood = fixture; lastGoodResult = result;
                }
                if (!fixture.expectStderrEmpty) lastTrap = fixture;
            } catch (error) { record.error = {code: error.code, message: error.message}; }
        }
        requireValue(lastGood && lastTrap, 'suite needs both a passing program and an interpreter refusal');
        async function control(name, action) {
            const record = {name, status: 'failed'};
            report.controls.push(record);
            try { await action(); record.status = 'passed'; }
            catch (error) { record.error = {code: error.code, message: error.message}; }
        }
        await control('oracle-rejects-wrong-status-and-bytes', async () => {
            for (const changed of [{...lastGoodResult, exitCode: lastGood.expectStatus + 1},
                {...lastGoodResult, stdout: new Uint8Array([...lastGoodResult.stdout, 1])}]) {
                let refused = false;
                try { checkEm64Result(lastGood, changed, payload.package); } catch { refused = true; }
                requireValue(refused, 'comparison oracle accepted a wrong success-shaped result');
            }
        });
        await control('fresh-state-after-interpreter-refusal', async () => {
            checkEm64Result(lastTrap, await run(lastTrap), payload.package);
            checkEm64Result(lastGood, await run(lastGood), payload.package);
        });
        await control('fresh-files-and-repeat-on-one-runner', async () => {
            const sentinel = Uint8Array.of(0, 0x80, 0xff, 0x37);
            checkEm64Result(lastGood, await run(lastGood, {'em64-sentinel.bin': sentinel}),
                payload.package, {'em64-sentinel.bin': hex(sentinel)});
            checkEm64Result(lastGood, await run(lastGood), payload.package);
        });
        const executed = report.cases.filter(row => row.status === 'passed');
        const excluded = report.cases.filter(row => row.status === 'refused-as-required');
        requireValue(executed.length > 0 && excluded.length > 0
            && executed.some(row => row.model === 'em22') && executed.some(row => row.model === 'em44'),
            'missing executed/refused model coverage');
        requireValue(report.cases.length === payload.cases.length
            && executed.length + excluded.length === payload.cases.length
            && report.controls.every(row => row.status === 'passed'), 'one or more cases or controls failed');
        report.summary = {executedCases: executed.length, refusedEm24Cases: excluded.length,
            controls: report.controls.length};
        report.status = 'passed';
    } catch (error) { report.error = {code: error.code, message: error.message}; }
    finally { runner?.dispose(); }
    return report;
}

if (typeof process !== 'undefined' && process.versions?.node && process.argv[1]) {
    const {pathToFileURL} = await import('node:url');
    if (import.meta.url === pathToFileURL(process.argv[1]).href) {
        const {readFile, writeFile, mkdir} = await import('node:fs/promises');
        const {dirname, resolve} = await import('node:path');
        requireValue(process.argv.length === 5, 'usage: em64-values.mjs PACKAGE CASES_JSON OUTPUT_JSON');
        const baseURL = pathToFileURL(resolve(process.argv[2]) + '/');
        const payload = JSON.parse(await readFile(process.argv[3], 'utf8'));
        const {createEmRunner} = await import(new URL('em.mjs', baseURL));
        const report = await qualifyEm64(createEmRunner, payload, baseURL);
        report.engine = {name: 'node', version: process.versions.node};
        await mkdir(dirname(resolve(process.argv[4])), {recursive: true});
        await writeFile(process.argv[4], JSON.stringify(report, null, 2) + '\n');
        console.log('EM64 public runner:', report.status, JSON.stringify(report.summary ?? report.error));
        process.exitCode = report.status === 'passed' ? 0 : 1;
    }
}
