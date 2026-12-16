/* Public request validation must finish before worker startup or large copies. */
import assert from 'node:assert/strict';
import {writeFile} from 'node:fs/promises';
import {createCompiler} from '../../wasm/ack.mjs';

const MAX_INPUT_BYTES = 1024 * 1024;
const source = 'int main(void) { return 0; }\n';
const results = [];
const compiler = createCompiler();
const stopped = new AbortController();
stopped.abort();

// An already-aborted signal is checked after normalization. Accepted input
// reaches ABORTED without loading a package or starting a worker; malformed
// input must retain its more useful request error.
async function rejected(files, code, options = {}) {
    await assert.rejects(compiler.compile({files, ...options}, {signal: stopped.signal}),
        error => error.code === code);
}

async function control(name, action) {
    try {
        await action();
        results.push({name, status: 'passed'});
    } catch (error) {
        results.push({name, status: 'failed', message: error.message});
    }
}

async function encodedLengths(action) {
    const Original = globalThis.TextEncoder;
    const lengths = [];
    globalThis.TextEncoder = class extends Original {
        encode(text) {
            lengths.push(text.length);
            return super.encode(text);
        }
    };
    try { await action(lengths); }
    finally { globalThis.TextEncoder = Original; }
}

try {
    for (const path of ['-main.c', '-O1.c', '-sources/main.c', 'src/-main.c']) {
        for (const explicit of [false, true]) {
            await control(`driver-option-path:${path}:${explicit ? 'explicit' : 'inferred'}`, () =>
                rejected({[path]: source}, 'INVALID_REQUEST',
                    explicit ? {entrypoints: [path]} : {}));
        }
    }
    for (const path of ['main-test.c', 'src/main-test.c', 'src/-headers/main-test.c']) {
        await control(`safe-hyphen-path:${path}`, () => rejected({[path]: source,
            '-root.h': '#define ROOT 1\n', 'src/-headers/-value.h': '#define VALUE 2\n'}, 'ABORTED'));
    }
    await control('oversized-text-before-encoding', () => encodedLengths(async lengths => {
        await rejected({'main.c': ' '.repeat(MAX_INPUT_BYTES + 1)}, 'INPUT_LIMIT');
        assert.deepEqual(lengths, []);
    }));
    await control('cumulative-text-before-encoding', () => encodedLengths(async lengths => {
        await rejected({'main.c': source, 'unused.h': ' '.repeat(MAX_INPUT_BYTES)}, 'INPUT_LIMIT');
        assert.deepEqual(lengths, [source.length]);
    }));
    for (const cumulative of [false, true]) {
        await control(`${cumulative ? 'cumulative' : 'oversized'}-bytes-before-copy`, async () => {
            let iterations = 0;
            class SourceBytes extends Uint8Array {
                [Symbol.iterator]() { iterations++; return super[Symbol.iterator](); }
            }
            const bytes = new SourceBytes(MAX_INPUT_BYTES + (cumulative ? 0 : 1));
            await rejected(cumulative ? {'main.c': source, 'unused.h': bytes} : {'main.c': bytes}, 'INPUT_LIMIT');
            assert.equal(iterations, 0, 'oversized source must not be iterated before rejection');
        });
    }
    await control('byte-subclass-does-not-run-iterator', async () => {
        class SourceBytes extends Uint8Array {
            [Symbol.iterator]() { throw new Error('caller iterator must not run'); }
        }
        await rejected({'main.c': new SourceBytes(new TextEncoder().encode(source))}, 'ABORTED');
    });
    await control('byte-subclass-cannot-hide-backing-size', async () => {
        const bytes = new Uint8Array(MAX_INPUT_BYTES + 1);
        Object.defineProperty(bytes, 'byteLength', {
            get() { throw new Error('caller byteLength getter must not run'); },
        });
        await rejected({'main.c': bytes}, 'INPUT_LIMIT');
    });
    await control('exact-text-byte-limit', () =>
        rejected({'main.c': source + ' '.repeat(MAX_INPUT_BYTES - source.length)}, 'ABORTED'));
    await control('exact-typed-array-byte-limit', () =>
        rejected({'main.c': new Uint8Array(MAX_INPUT_BYTES)}, 'ABORTED'));
    await control('exact-multibyte-byte-limit', () =>
        rejected({'main.c': '\u00e9'.repeat(MAX_INPUT_BYTES / 2)}, 'ABORTED'));
    await control('multibyte-encoding-exceeds-limit', () =>
        rejected({'main.c': '\u00e9'.repeat(MAX_INPUT_BYTES / 2) + 'x'}, 'INPUT_LIMIT'));
    await control('cumulative-multibyte-encoding-exceeds-limit', () =>
        rejected({'main.c': source, 'unused.h': '\u00e9'.repeat(MAX_INPUT_BYTES / 2)}, 'INPUT_LIMIT'));
    const providerFiles = {'main.p': 'program main; begin end.', 'second.p': '', 'provider/crc.c': ''};
    const provider = {schemaVersion: 1, id: 'crisplib.crc16.c89', model: 'em44', sources: ['provider/crc.c']};
    const request = {language: 'pascal', target: 'em44', entrypoints: ['main.p'], pascalProvider: provider};
    await control('explicit Pascal provider', () => rejected(providerFiles, 'ABORTED', request));
    await control('explicit EM22 Pascal provider', () => rejected(providerFiles, 'ABORTED',
        {...request, target: 'em22', pascalProvider: {...provider, model: 'em22'}}));
    await control('Pascal provider must match EM22', () => rejected(providerFiles, 'INVALID_REQUEST',
        {...request, target: 'em22'}));
    await control('explicit CP/M Pascal provider uses EM22', () => rejected(providerFiles, 'ABORTED',
        {...request, target: 'cpm', pascalProvider: {...provider, model: 'em22'}}));
    await control('CP/M Pascal provider rejects EM44', () => rejected(providerFiles, 'INVALID_REQUEST',
        {...request, target: 'cpm'}));
    await control('Pascal provider requires a supported target', () => rejected(providerFiles, 'INVALID_REQUEST',
        {...request, target: 'em24', pascalProvider: {...provider, model: 'em24'}}));
    for (const [name, change] of [
        ['unknown provider version', {schemaVersion: 2}],
        ['unknown provider field', {startup: 'c'}],
        ['missing provider identity', {id: ''}],
        ['non-source provider', {sources: ['main.p']}],
        ['duplicate provider source', {sources: ['provider/crc.c', 'provider/crc.c']}],
        ['sparse provider list', {sources: Array(1)}]
    ]) {
        await control(name, () => rejected(providerFiles, 'INVALID_REQUEST',
            {...request, pascalProvider: {...provider, ...change}}));
    }
    await control('provider snapshots indexed source names', () => {
        class Names extends Array {
            [Symbol.iterator]() { throw new Error('caller iterator must not run'); }
        }
        return rejected(providerFiles, 'ABORTED',
            {...request, pascalProvider: {...provider, sources: Names.of('provider/crc.c')}});
    });
    await control('one Pascal main', () => rejected(providerFiles, 'INVALID_REQUEST',
        {...request, entrypoints: ['main.p', 'second.p']}));
} finally {
    compiler.dispose();
}

const report = {controls: results.length, passed: results.filter(result => result.status === 'passed').length,
    failed: results.filter(result => result.status === 'failed').length, results};
if (process.argv[2]) await writeFile(process.argv[2], JSON.stringify(report, null, 2) + '\n');
for (const result of results.filter(result => result.status === 'failed')) console.error(result.name + ': ' + result.message);
console.log(`Wasm request API: ${report.passed}/${report.controls} controls passed`);
if (report.failed) process.exitCode = 1;
