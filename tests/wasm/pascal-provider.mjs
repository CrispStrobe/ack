/* Compile the upstream CRC test from source with both explicitly selected providers. */
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {mkdir, mkdtemp, readFile, rm, writeFile} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {dirname, join, resolve, sep} from 'node:path';
import {pathToFileURL} from 'node:url';

const [pkg, sdk, crispLib, receiptPath, target = 'em44'] = process.argv.slice(2);
assert.ok(pkg && sdk && crispLib && receiptPath && ['em22', 'em44'].includes(target) && process.argv.length <= 7,
    'Usage: node tests/wasm/pascal-provider.mjs PACKAGE NATIVE_ACKDIR CRISPLIB_CHECKOUT RECEIPT.json [em22|em44]');
const baseURL = pathToFileURL(resolve(pkg) + sep);
const {createCompiler, getCompilerCapabilities} = await import(new URL('ack.mjs', baseURL));
const {createEmRunner, emLoadImageModel} = await import(new URL('em.mjs', baseURL));
const revision = 'c01a533da25b42ab70c35d2cbcabfff32e487dd2';
const paths = {
    'main.p': 'tests/ack/check.p',
    'crc16-type.p.inc': 'pascal/core/crc16-type.p.inc',
    'crc16.p.inc': 'pascal/core/crc16.p.inc',
    'crc16-external.p.inc': 'bindings/ack/crc16-external.p.inc',
    'provider/crc_adapter.c': 'bindings/ack/crc_adapter.c',
    'provider/crc16.c': 'c/core/crc16.c',
    'provider/include/crisp/crc16.h': 'include/crisp/crc16.h',
    'provider/include/crisp/types.h': 'include/crisp/types.h'
};
const files = Object.fromEntries(Object.entries(paths).map(([name, path]) => [name,
    execFileSync('git', ['-C', resolve(crispLib), 'show', revision + ':' + path], {encoding: 'utf8'})]));
const provider = {schemaVersion: 1, id: 'crisplib.crc16.c89', model: target,
    sources: ['provider/crc_adapter.c', 'provider/crc16.c']};
const base = {language: 'pascal', target, optimize: 1, entrypoints: ['main.p'], output: 'program.out'};
const caps = await getCompilerCapabilities({baseURL});
assert.equal(caps.targetDetails[target].pascalCProviderVersion, 1);
const bytes = target === 'em22' ? 2 : 4;
const otherModel = target === 'em22' ? 'em44' : 'em22';
const sha = bytes => createHash('sha256').update(bytes).digest('hex');
const manifestBytes = await readFile(new URL('manifest.json', baseURL));
const native = resolve(sdk, 'bin/ack');
const emInt = resolve(sdk, 'lib/ack/em_int');
const report = {
    schemaVersion: 1, packageSource: JSON.parse(manifestBytes).source, manifestSha256: sha(manifestBytes),
    facadeSha256: sha(await readFile(new URL('ack.mjs', baseURL))),
    workerRuntimeSha256: sha(await readFile(new URL('runtime.mjs', baseURL))),
    nativeDriverSha256: sha(await readFile(native)), nativeInterpreterSha256: sha(await readFile(emInt)),
    crispLibRevision: revision, files: Object.fromEntries(Object.entries(files).map(([name, data]) =>
        [name, {path: paths[name], sha256: sha(data)}])), options: base, provider, mainSources: {}, runs: [], refusals: []
};
const compiler = createCompiler({baseURL, timeoutMs: 90000});
const runner = createEmRunner({baseURL, timeoutMs: 30000});
async function refusal(name, request, code, message) {
    await assert.rejects(compiler.compile(request), error => {
        assert.equal(error.code, code, name);
        assert.match(error.message, message, name);
        report.refusals.push({name, code, diagnostic: error.message});
        return true;
    });
}
try {
    const editor = await readFile(new URL('./pascal/crc-editor.p', import.meta.url), 'utf8');
    const editedInput = editor.replace('123456789', '123456788');
    for (const [name, mixed, source, expected] of [
        ['standalone', false, files['main.p'], 'CRC16 OK\n'],
        ['c89', true, files['main.p'], 'CRC16 OK\n'],
        ['edited-c89', true, files['main.p'].replace('expect(41, 177, 0)', 'expect(41, 176, 0)'), 'CRC16 FAILED\n'],
        ['editor-standalone', false, editor, '10673\n'],
        ['editor-c89', true, editor, '10673\n'],
        ['edited-input-standalone', false, editedInput, '14736\n'],
        ['edited-input-c89', true, editedInput, '14736\n']
    ]) {
        const selected = Object.fromEntries(Object.entries(files).filter(([path]) => mixed
            ? path !== 'crc16.p.inc' : ['main.p', 'crc16-type.p.inc', 'crc16.p.inc'].includes(path)));
        selected['main.p'] = source;
        report.mainSources[sha(source)] = source;
        const extra = mixed ? {pascalProvider: provider} : {defines: {CRISP_PASCAL_ONLY: null}};
        const result = await compiler.compile({...base, files: selected, ...extra});
        assert.deepEqual(result.pascalProvider, extra.pascalProvider);
        assert.deepEqual(emLoadImageModel(result.artifact), {word: bytes, pointer: bytes});
        const cStages = result.stages.filter(stage => stage.program.endsWith('/em_cemcom.ansi'));
        assert.equal(cStages.length, mixed ? 2 : 0);
        const link = result.stages.find(stage => stage.program.endsWith('/em_ass'));
        assert.ok(link.args.includes(`/ack/share/ack/${target}/pascal.m`) &&
            link.args.includes(`/ack/share/ack/${target}/libpascal.a`));
        assert.ok(!link.args.includes(`/ack/share/ack/${target}/c-ansi.m`));
        const args = ['-m' + target, '-O1', ...(mixed ? ['-.p', '-Iprovider/include'] : ['-DCRISP_PASCAL_ONLY']),
            'main.p', ...(mixed ? provider.sources : []), '-o', 'program.out'];
        const cwd = await mkdtemp(join(tmpdir(), 'ack-pascal-provider-'));
        try {
            for (const [name, data] of Object.entries(selected)) {
                const path = join(cwd, name);
                await mkdir(dirname(path), {recursive: true});
                await writeFile(path, data);
            }
            execFileSync(native, args, {cwd, env: {...process.env, ACKDIR: resolve(sdk)}, timeout: 30000});
            const image = await readFile(join(cwd, 'program.out'));
            assert.deepEqual(image, Buffer.from(result.artifact), 'Native/worker image mismatch: ' + name);
            const nativeOutput = execFileSync(emInt, ['program.out'], {cwd, timeout: 30000});
            const run = await runner.run({artifact: result.artifact});
            assert.equal(nativeOutput.toString(), expected);
            assert.deepEqual(Buffer.from(run.stdout), nativeOutput);
            assert.equal(run.model, target);
            assert.equal(run.exitCode, 0);
            assert.equal(run.stderr.byteLength, 0);
            report.runs.push({name, mixed, inputFiles: Object.keys(selected), sourceSha256: sha(selected['main.p']),
                nativeArgs: args, linkArgs: link.args, bytes: image.length, imageSha256: sha(image),
                nativeExitCode: 0, workerExitCode: run.exitCode, stdout: expected, runner: run.runner});
        } finally {
            await rm(cwd, {recursive: true, force: true});
        }
    }
    const request = {...base, files, pascalProvider: provider};
    await refusal('unselected C files', {...base, files}, 'COMPILE_FAILED', /Unresolved references[\s\S]+clcrc(step|block)/);
    await refusal('legacy mixed request', {...base, files, entrypoints: ['main.p', ...provider.sources]},
        'INVALID_REQUEST', /one language/);
    await refusal('provider model', {...request, pascalProvider: {...provider, model: otherModel}},
        'INVALID_REQUEST', /matching EM22 or EM44/);
    await refusal('requested target', {...request, target: otherModel}, 'INVALID_REQUEST', /matching EM22 or EM44/);
    await refusal('runtime override', {...request, runtime: 'c'}, 'UNSUPPORTED_OPTION', /only to language em/);
    await refusal('missing source', {...request, pascalProvider: {...provider, sources: ['provider/missing.c']}},
        'INVALID_REQUEST', /supplied .c files/);
    await refusal('outside namespace', {...request, files: {...files, 'other.c': ''},
        pascalProvider: {...provider, sources: ['other.c']}}, 'INVALID_REQUEST', /under provider/);
    await refusal('intermediate collision', {...request, files: {...files, 'crc16.m': ''}}, 'INVALID_REQUEST', /overwrite/);
    await refusal('duplicate symbol', {...request, files: {...files, 'provider/second.c': files['provider/crc16.c']},
        pascalProvider: {...provider, sources: [...provider.sources, 'provider/second.c']}},
        'COMPILE_FAILED', /global pro 'cl_crc16_byte' redeclared/);
    await mkdir(dirname(resolve(receiptPath)), {recursive: true});
    await writeFile(receiptPath, JSON.stringify(report, null, 2) + '\n');
    console.log(target.toUpperCase() + ' Pascal CRC: seven native/worker image and execution comparisons, nine refusals passed');
} finally {
    runner.dispose();
    compiler.dispose();
}
