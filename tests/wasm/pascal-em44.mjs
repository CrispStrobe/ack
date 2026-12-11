/* Reproduce ACK-PAS-01 with the distributed JS API and a native ACK SDK. */
import assert from 'node:assert/strict';
import {execFileSync, spawnSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {mkdir, mkdtemp, readFile, rm, writeFile} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {dirname, join, resolve, sep} from 'node:path';
import {pathToFileURL} from 'node:url';

const [packageDir, sdkDir, receiptFile] = process.argv.slice(2);
assert.ok(packageDir && sdkDir && receiptFile && process.argv.length === 5,
    'Usage: node tests/wasm/pascal-em44.mjs PACKAGE NATIVE_ACKDIR RECEIPT.json');
const baseURL = pathToFileURL(resolve(packageDir) + sep);
const {createCompiler, getCompilerCapabilities} = await import(new URL('ack.mjs', baseURL));
const {createEmRunner, emLoadImageModel} = await import(new URL('em.mjs', baseURL));
const manifestBytes = await readFile(new URL('manifest.json', baseURL));
const manifest = JSON.parse(manifestBytes);
const sha = bytes => createHash('sha256').update(bytes).digest('hex');
const caps = await getCompilerCapabilities({baseURL});
const target = caps.targetDetails.em44;
assert.ok(target.languages.includes('pascal') && target.stages.includes('/ack/lib/ack/em_int'));
const compiler = createCompiler({baseURL, timeoutMs: 90000});
const runner = createEmRunner({baseURL, timeoutMs: 30000});
const native = resolve(sdkDir, 'bin/ack');
const interpreter = resolve(sdkDir, 'lib/ack/em_int');
const cwd = await mkdtemp(join(tmpdir(), 'ack-pascal-'));
const nativeOptions = {cwd, env: {...process.env, ACKDIR: resolve(sdkDir)}, timeout: 30000, maxBuffer: 65536};
const nativeArgs = ['-mem44', '-O1', 'main.p', '-o', 'program.out'];
const options = {language: 'pascal', target: 'em44', optimize: 1, entrypoints: ['main.p'], output: 'program.out'};
const fixture = await readFile(new URL('./pascal/classical-console.p', import.meta.url), 'utf8');
const typeError = 'program probe(output);\nvar value: integer;\nbegin\n  value := true\nend.\n';
// Units are accepted since Pascal Wave 13; a library is still not a
// compilation unit ACK knows.
const unsupportedUnit = 'library example;\nbegin\nend.\n';
const receipt = {
    schemaVersion: 1, profile: 'classical-console-v1', packageSource: manifest.source,
    manifestSha256: sha(manifestBytes), nativeDriverSha256: sha(await readFile(native)),
    nativeRunnerSha256: sha(await readFile(interpreter)), nativeArgs, options, runs: [], refusals: []
};
try {
    for (const [name, source, expected] of [
        ['original', fixture, '42\n'], ['edited', fixture.replace('fill(7)', 'fill(9)'), '54\n']
    ]) {
        await writeFile(join(cwd, 'main.p'), source);
        const compiled = await compiler.compile({...options, files: {'main.p': source}});
        assert.equal(compiled.target, 'em44');
        assert.equal(compiled.exitCode, 0);
        assert.deepEqual(emLoadImageModel(compiled.artifact), {word: 4, pointer: 4});
        const link = compiled.stages.find(stage => stage.program === '/ack/lib/ack/em_ass');
        assert.ok(link?.args.includes('/ack/share/ack/em44/pascal.m'));
        assert.ok(link.args.includes('/ack/share/ack/em44/libpascal.a'));
        execFileSync(native, nativeArgs, nativeOptions);
        const nativeImage = await readFile(join(cwd, 'program.out'));
        assert.deepEqual(nativeImage, Buffer.from(compiled.artifact), 'Native and worker linked bytes');
        const nativeRun = spawnSync(interpreter, ['program.out'], nativeOptions);
        assert.ifError(nativeRun.error);
        assert.equal(nativeRun.status, 0);
        assert.equal(nativeRun.stderr.toString(), '');
        assert.equal(nativeRun.stdout.toString(), expected);
        const run = await runner.run({artifact: compiled.artifact});
        assert.equal(run.model, 'em44');
        assert.equal(run.exitCode, nativeRun.status);
        assert.deepEqual(Buffer.from(run.stdout), nativeRun.stdout);
        assert.deepEqual(Buffer.from(run.stderr), nativeRun.stderr);
        receipt.runs.push({name, source, sourceSha256: sha(source), bytes: nativeImage.length,
            imageSha256: sha(nativeImage), linkArgs: link.args, nativeExitCode: nativeRun.status,
            workerExitCode: run.exitCode, stdout: expected, stderr: '', runner: run.runner});
    }
    for (const [name, source, diagnostic] of [
        ['assignment', typeError, /"main\.p", line 4: type incompatibility in assignment/],
        ['unsupported-unit', unsupportedUnit, /"main\.p", line 1: "library": unexpected identifier before block/]
    ]) {
        await writeFile(join(cwd, 'main.p'), source);
        const failure = spawnSync(native, nativeArgs, nativeOptions);
        assert.ifError(failure.error);
        assert.ok(Number.isInteger(failure.status) && failure.status !== 0, 'Native compile must reject ' + name);
        assert.match(failure.stderr.toString(), diagnostic);
        await assert.rejects(compiler.compile({...options, files: {'main.p': source}}), error => {
            assert.equal(error.code, 'COMPILE_FAILED');
            assert.match(error.diagnostics, diagnostic);
            receipt.refusals.push({name, source, sourceSha256: sha(source), nativeExitCode: failure.status,
                nativeDiagnostic: failure.stderr.toString(), workerDiagnostic: error.diagnostics});
            return true;
        });
    }
    await mkdir(dirname(resolve(receiptFile)), {recursive: true});
    await writeFile(receiptFile, JSON.stringify(receipt, null, 2) + '\n');
    console.log('EM44 Pascal native and worker compile/link/run: 42, edited 54, two diagnostic controls passed');
} finally {
    compiler.dispose();
    runner.dispose();
    await rm(cwd, {recursive: true, force: true});
}
