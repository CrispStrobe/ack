/* Replay independently expected EM values through the public runner.
 * Shared by Node and Chromium/Firefox/WebKit; EM24 stays an explicit API refusal.
 * Node entry: node em64-values.mjs PACKAGE CASES_JSON OUTPUT_JSON
 */
const requireValue = (condition, message) => { if (!condition) throw new Error(message); };
const hex = bytes => Array.from(bytes, byte => byte.toString(16).padStart(2, '0')).join('');
const unhex = text => Uint8Array.from(text.match(/../g) ?? [], byte => Number.parseInt(byte, 16));
const unbase64 = text => Uint8Array.from(atob(text), character => character.charCodeAt(0));
const sha256 = async bytes => hex(new Uint8Array(await crypto.subtle.digest('SHA-256', bytes)));
const canonical = value => JSON.stringify(value, (key, item) => item && typeof item === 'object'
    && !Array.isArray(item) ? Object.fromEntries(Object.entries(item).sort(([a], [b]) => a.localeCompare(b))) : item);
const fatalDiagnostics = new Set(['Illegal odd or zero argument', 'Illegal instruction', 'Divide by 0', 'Integer overflow', 'Conversion error']);
const fraWarning = 'Returned function result may be garbled';
const floatWarning = 'Local float expected';
const coreFields = ['wsize', 'psize', 'ML', 'HB', 'DB', 'NProc', 'PI', 'PC', 'HP', 'SP', 'LB', 'AB',
    'ES', 'ES_def', 'OnTrap', 'IgnMask', 'TrapPI', 'FRASize', 'FRA_def', 'HL', 'SL'];
const expectedIgnoreMask = fixture => {
    const mask = fixture.expectIgnoreMask === undefined ? 0 : fixture.expectIgnoreMask;
    requireValue(Number.isInteger(mask) && mask >= 0 && mask <= 0xffff,
        fixture.name + ': invalid expected ignore mask');
    return mask;
};

/* A fatal interpreter trap deliberately returns int.core. Check its existing
 * checked-interpreter layout and bind its text to the actual input image. Heap
 * and stack bytes also contain host-specific arguments/environment, so an exact
 * native/Wasm dump comparison would not be a valid oracle. */
export function checkEm64CoreDump(fixture, bytes) {
    const reject = message => requireValue(false, fixture.name + ': ' + message);
    const ignoreMask = expectedIgnoreMask(fixture);
    if (!(bytes instanceof Uint8Array) || bytes.length > 16 * 1024 * 1024) reject('invalid core bytes');
    const fields = {};
    let offset = 0;
    for (const key of coreFields) {
        const end = bytes.indexOf(10, offset);
        if (end < offset || end >= 2048) reject('missing or oversized core header');
        const line = new TextDecoder().decode(bytes.subarray(offset, end));
        const match = new RegExp('^' + key + '=(-?(?:0|[1-9][0-9]*))$').exec(line);
        if (!match || !Number.isSafeInteger(Number(match[1]))) reject('invalid core field ' + key);
        fields[key] = Number(match[1]);
        offset = end + 1;
    }
    const artifact = fixture.artifact;
    if (!(artifact instanceof Uint8Array) || artifact.length < 16) reject('missing core input image');
    const image = new DataView(artifact.buffer, artifact.byteOffset, artifact.byteLength);
    const word = image.getUint16(8, true), pointer = image.getUint16(10, true);
    if (![2, 4].includes(pointer) || ![2, 4].includes(word)
        || artifact.length < 16 + 8 * pointer
        || fixture.model !== `em${word}${pointer}`
        || fields.wsize !== word || fields.psize !== pointer) reject('wrong core data model');
    const readPointer = at => pointer === 2 ? image.getUint16(at, true) : image.getUint32(at, true);
    const textStart = 16 + 8 * pointer;
    const textBytes = readPointer(16), procedures = readPointer(16 + 2 * pointer);
    const staticBytes = readPointer(16 + 5 * pointer);
    if (textStart + textBytes > artifact.length || fields.DB !== textBytes || fields.NProc !== procedures
        || hex(bytes.subarray(offset, offset + textBytes)) !== hex(artifact.subarray(textStart, textStart + textBytes))) {
        reject('core text or procedure count differs from input image');
    }
    if (!(fields.ML >= 0 && fields.ML < 2 ** (8 * pointer)
        && fields.PI >= 0 && fields.PI < procedures && fields.PC > 0 && fields.PC <= textBytes
        && fields.HB >= staticBytes && fields.HP >= fields.HB && fields.HP <= fields.HL
        && fields.HL < fields.SL && fields.SL <= fields.SP && fields.SP <= fields.ML + 1
        && fields.LB >= fields.SP && fields.LB <= fields.ML + 1
        && fields.AB >= fields.LB && fields.AB <= fields.ML + 1
        && fields.OnTrap === 2
        && fields.FRASize >= 0 && fields.FRASize <= 8)) reject('inconsistent fatal core registers');
    if (fields.IgnMask !== ignoreMask) reject('core ignore mask differs from fixture expectation');
    if (fixture.expectFraDefined !== undefined
        && (typeof fixture.expectFraDefined !== 'boolean' || fields.FRA_def !== Number(fixture.expectFraDefined))) {
        reject('wrong function result validity in core');
    }
    if (fixture.expectFraSize !== undefined && fields.FRASize !== fixture.expectFraSize) {
        reject('wrong function result size in core');
    }
    if (fixture.expectStackBytes !== undefined && fields.LB - fields.SP !== fixture.expectStackBytes) {
        reject('wrong operand stack size in core');
    }
    // Checked em_int includes shadow bytes for data, stack and its eight-byte FRA.
    const bodyBytes = textBytes + 2 * (fields.HL + fields.ML + 1 - fields.SL + 8);
    if (bytes.length !== offset + bodyBytes) reject('truncated or extended core body');
    return {headerBytes: offset, ...fields};
}

export function checkEm64Result(fixture, result, packageIdentity, expectedFiles = fixture.expectFilesHex ?? {}) {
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
    if (fixture.expectFraWarning !== undefined) {
        requireValue(result.messages instanceof Uint8Array
            && new TextDecoder().decode(result.messages).includes(fraWarning) === fixture.expectFraWarning,
            fixture.name + ': wrong function result warning');
    }
    if (fixture.expectFloatWarning !== undefined) {
        requireValue(result.messages instanceof Uint8Array
            && new TextDecoder().decode(result.messages).includes(floatWarning) === fixture.expectFloatWarning,
            fixture.name + ': wrong floating type warning');
    }
    requireValue(result.model === fixture.model && result.target === fixture.model,
        fixture.name + ': wrong EM data model');
    requireValue(result.manifestSha256 === packageIdentity.manifestSha256
        && canonical(result.source) === canonical(packageIdentity.source)
        && canonical(result.runner) === canonical(packageIdentity.runner),
        fixture.name + ': wrong package/source/runner identity');
    requireValue(result.files && typeof result.files === 'object'
        && Object.values(result.files).every(bytes => bytes instanceof Uint8Array),
        fixture.name + ': returned files are not byte arrays');
    const files = {...result.files};
    if (fixture.expectCoreDump) {
        requireValue(fixture.expectStatus === 1 && !fixture.expectStderrEmpty
            && fatalDiagnostics.has(fixture.expectStderrIncludes), fixture.name + ': unexpected core contract');
        requireValue(new TextDecoder().decode(result.stderr).includes(
            `(Fatal error) program.out: trap "${fixture.expectStderrIncludes}" not caught`),
            fixture.name + ': wrong fatal trap');
        checkEm64CoreDump(fixture, files['int.core']);
        delete files['int.core'];
    }
    requireValue(canonical(Object.fromEntries(Object.entries(files).map(
        ([name, bytes]) => [name, hex(bytes)]))) === canonical(expectedFiles),
        fixture.name + ': wrong returned files or state leaked across runs');
}

export async function qualifyEm64(em, payload, baseURL) {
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
                && fixture.expectStdoutHex.length % 2 === 0 && typeof fixture.expectStderrEmpty === 'boolean'
                && typeof fixture.expectCoreDump === 'boolean',
                'invalid fixture expectations: ' + fixture.name);
            expectedIgnoreMask(fixture);
            fixture.artifact = unbase64(fixture.artifactBase64);
            requireValue(await sha256(fixture.artifact) === fixture.artifactSha256,
                'image changed: ' + fixture.name);
            const bytes = fixture.artifact;
            requireValue(bytes.length >= 16 && bytes[0] === 0xad && bytes[1] === 0x0e
                && fixture.model === `em${bytes[8] | bytes[9] << 8}${bytes[10] | bytes[11] << 8}`,
                'image/model mismatch: ' + fixture.name);
        }
        runner = em.createEmRunner({baseURL, timeoutMs: 20000});
        function inputFiles(fixture) {
            const files = Object.fromEntries(Object.entries(fixture.inputFilesHex ?? {})
                .map(([name, data]) => [name, unhex(data)]));
            if (fixture.inputRecords) {
                const bytes = em.encodeEm64Records(fixture.inputRecords);
                requireValue(hex(bytes) === fixture.inputFilesHex['records.bin'],
                    fixture.name + ': decimal input differs from native bytes');
                files['records.bin'] = bytes;
            }
            return files;
        }
        const run = (fixture, files = inputFiles(fixture)) => runner.run({artifact: fixture.artifact, files,
            instructionLimit: 10000000, maxOutputBytes: 65536});
        let lastGood, lastGoodResult, lastTrap, lastTrapResult, binaryFixture, binaryResult;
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
                record.filesHex = Object.fromEntries(Object.entries(result.files).map(([name, bytes]) => [name, hex(bytes)]));
                record.runner = result.runner;
                record.manifestSha256 = result.manifestSha256;
                record.executed = true;
                checkEm64Result(fixture, result, payload.package);
                if (fixture.inputRecords) {
                    const kinds = fixture.inputRecords.map(row => row.kind);
                    record.resultRecords = em.decodeEm64Records(result.files['result.bin'], kinds);
                    requireValue(canonical(record.resultRecords) === canonical(fixture.resultRecords),
                        fixture.name + ': decimal output differs from native oracle');
                }
                record.status = 'passed';
                if (fixture.expectStatus === 0 && fixture.expectStderrEmpty) {
                    if (fixture.expectFilesHex?.['result.bin']) {
                        binaryFixture = fixture; binaryResult = result;
                    } else if (fixture.expectFilesHex === undefined) {
                        lastGood = fixture; lastGoodResult = result;
                    }
                }
                if (fixture.expectCoreDump) { lastTrap = fixture; lastTrapResult = result; }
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
                {...lastGoodResult, stdout: new Uint8Array([...lastGoodResult.stdout, 1])},
                {...lastGoodResult, files: lastTrapResult.files}]) {
                let refused = false;
                try { checkEm64Result(lastGood, changed, payload.package); } catch { refused = true; }
                requireValue(refused, 'comparison oracle accepted a wrong success-shaped result');
            }
            const warned = new TextDecoder().decode(lastGoodResult.messages).includes(fraWarning);
            let refused = false;
            try { checkEm64Result({...lastGood, expectFraWarning: !warned}, lastGoodResult, payload.package); }
            catch { refused = true; }
            requireValue(refused, 'comparison oracle accepted a wrong function result warning');
            const floatWarned = new TextDecoder().decode(lastGoodResult.messages).includes(floatWarning);
            refused = false;
            try { checkEm64Result({...lastGood, expectFloatWarning: !floatWarned}, lastGoodResult, payload.package); }
            catch { refused = true; }
            requireValue(refused, 'comparison oracle accepted a wrong floating type warning');
        });
        await control('oracle-rejects-missing-corrupt-or-extra-core-and-wrong-trap', async () => {
            const core = lastTrapResult.files['int.core'];
            const header = checkEm64CoreDump(lastTrap, core);
            for (const changed of [{expectFraDefined: header.FRA_def === 0},
                {expectFraSize: header.FRASize ^ 1}, {expectStackBytes: header.LB - header.SP + header.wsize}]) {
                let refused = false;
                try { checkEm64CoreDump({...lastTrap, ...changed}, core); } catch { refused = true; }
                requireValue(refused, 'comparison oracle accepted wrong function result or stack registers');
            }
            const wrongText = core.slice(); wrongText[header.headerBytes] ^= 1;
            const wrongModel = core.slice(); wrongModel[6] = wrongModel[6] === 50 ? 52 : 50;
            const mutations = [
                {...lastTrapResult, files: {}},
                {...lastTrapResult, files: {'int.core': new Uint8Array()}},
                {...lastTrapResult, files: {'int.core': wrongText}},
                {...lastTrapResult, files: {'int.core': wrongModel}},
                {...lastTrapResult, files: {'int.core': core.subarray(0, core.length - 1)}},
                {...lastTrapResult, files: {...lastTrapResult.files, 'unexpected.bin': Uint8Array.of(1)}},
                {...lastTrapResult, stderr: new TextEncoder().encode('em_int: (Fatal error) program.out: trap "Wrong trap" not caught')},
                {...lastTrapResult, exitCode: 0, stderr: new Uint8Array(), files: {}},
            ];
            for (const changed of mutations) {
                let refused = false;
                try { checkEm64Result(lastTrap, changed, payload.package); } catch { refused = true; }
                requireValue(refused, 'comparison oracle accepted a missing/corrupt core, extra file or wrong trap');
            }
        });
        await control('oracle-rejects-wrong-ignore-mask', async () => {
            const core = lastTrapResult.files['int.core'];
            const header = checkEm64CoreDump(lastTrap, core);
            const changedHeader = new TextEncoder().encode(new TextDecoder().decode(
                core.subarray(0, header.headerBytes)).replace(/^IgnMask=[0-9]+$/m,
                'IgnMask=' + (header.IgnMask ^ 1)));
            requireValue(changedHeader.length === header.headerBytes, 'wrong-mask control changed header length');
            const wrongMask = core.slice();
            wrongMask.set(changedHeader);
            let refused = false;
            try {
                checkEm64Result(lastTrap, {...lastTrapResult,
                    files: {...lastTrapResult.files, 'int.core': wrongMask}}, payload.package);
            } catch { refused = true; }
            requireValue(refused, 'comparison oracle accepted a core with the wrong ignore mask');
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
        if (payload.cases.some(fixture => fixture.inputFilesHex !== undefined)) {
            requireValue(binaryFixture, 'missing successful binary-file transport case');
            await control('oracle-rejects-corrupt-binary-files', async () => {
                const output = binaryResult.files['result.bin'];
                const bytes = new DataView(output.buffer, output.byteOffset, output.byteLength);
                const exact = (1n << 53n) + 1n;
                let offset = 0;
                while (offset < bytes.byteLength && bytes.getBigUint64(offset, true) !== exact) offset += 8;
                requireValue(offset < bytes.byteLength, 'binary fixture does not distinguish an unsafe Number');
                const reversed = output.slice();
                reversed.subarray(offset, offset + 8).reverse();
                const changed = output.slice();
                changed[offset] ^= 1;
                const actualFiles = binaryResult.files;
                for (const files of [{...actualFiles, 'result.bin': changed},
                    {...actualFiles, 'result.bin': reversed},
                    {...actualFiles, 'result.bin': output.subarray(0, output.length - 1)},
                    {...actualFiles, 'extra.bin': Uint8Array.of(1)}]) {
                    let refused = false;
                    try { checkEm64Result(binaryFixture, {...binaryResult, files}, payload.package); }
                    catch { refused = true; }
                    requireValue(refused, 'binary-file oracle accepted changed, short or extra bytes');
                }
                const roundedInput = binaryFixture.inputRecords.map(row => row.decimal === exact.toString()
                    ? {...row, decimal: String(Number(exact))} : row);
                let roundedInputRejected = false;
                try { inputFiles({...binaryFixture, inputRecords: roundedInput}); }
                catch { roundedInputRejected = true; }
                requireValue(roundedInputRejected, 'accepted a rounded decimal input');
                const rounded = output.slice();
                new DataView(rounded.buffer).setBigUint64(offset, BigInt(Number(exact)), true);
                let refused = false;
                try {
                    checkEm64Result(binaryFixture, binaryResult, payload.package,
                        {...binaryFixture.expectFilesHex, 'result.bin': hex(rounded)});
                } catch { refused = true; }
                requireValue(refused, 'binary-file oracle accepted a rounded 2^53+1 expectation');
            });
            await control('fresh-binary-files-on-one-runner', async () => {
                const truncated = payload.cases.find(fixture => fixture.name === binaryFixture.name + '-short');
                requireValue(truncated, 'missing truncated binary-file transport case');
                checkEm64Result(binaryFixture, await run(binaryFixture), payload.package);
                checkEm64Result(truncated, await run(truncated), payload.package);
                checkEm64Result(lastGood, await run(lastGood), payload.package);
                checkEm64Result(binaryFixture, await run(binaryFixture), payload.package);
            });
        }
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
        const em = await import(new URL('em.mjs', baseURL));
        const report = await qualifyEm64(em, payload, baseURL);
        report.engine = {name: 'node', version: process.versions.node};
        await mkdir(dirname(resolve(process.argv[4])), {recursive: true});
        await writeFile(process.argv[4], JSON.stringify(report, null, 2) + '\n');
        console.log('EM64 public runner:', report.status, JSON.stringify(report.summary ?? report.error));
        process.exitCode = report.status === 'passed' ? 0 : 1;
    }
}
