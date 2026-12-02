/* Focused replay of PR #122's exact fixture through packaged native/Wasm ACK.
 * Source and package identities are explicit. This is not a full matrix gate.
 */
import assert from 'node:assert/strict';
import {spawnSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {mkdir, readFile, readdir, writeFile} from 'node:fs/promises';
import {join, resolve, sep} from 'node:path';
import {pathToFileURL} from 'node:url';
import {Worker} from 'node:worker_threads';

const [repoArg, revision, nativeArg, packageArg, outputArg] = process.argv.slice(2);
assert(repoArg && /^[0-9a-f]{40}$/.test(revision) && nativeArg && packageArg && outputArg,
    'Usage: node replay-local-initializers.mjs REPO REVISION ACKDIR PACKAGE_OR_native-only OUTPUT');
const repo = resolve(repoArg), native = resolve(nativeArg), output = resolve(outputArg);
const sha = bytes => createHash('sha256').update(bytes).digest('hex');
const record = bytes => ({bytes: bytes.length, sha256: sha(bytes)});
const sourcePath = 'tests/plat/core/localinit,e,.c';
const headerPath = 'tests/plat/lib/test.h';
function fromGit(path) {
    const result = spawnSync('git', ['-C', repo, 'show', `${revision}:${path}`], {timeout: 30000});
    assert.equal(result.status, 0, `Cannot read pinned ${path}: ${result.stderr}`);
    return result.stdout;
}
const fixtureBytes = fromGit(sourcePath), headerBytes = fromGit(headerPath);
const originalFixture = fixtureBytes.toString('utf8');
const beforeName = 'void _m_a_i_n(void)', afterName = 'void run_fixture(void)';
assert.equal(originalFixture.split(beforeName).length, 2, 'one original test entry point');
// The core fixture omits C CRT startup. A normal packaged C program owns
// _m_a_i_n in its CRT, so rename this test entry point without changing its body.
const fixture = originalFixture.replace(beforeName, afterName);
assert.equal(fixture.split('s9[8] == 9').length, 2, 'negative control must change one expectation');
const driver = `#include <stdio.h>
#include <stdlib.h>
#include "test.h"
extern void run_fixture(void);
static unsigned int failures;
void fail(unsigned int line) { (void)line; ++failures; }
void finished(void) {
    if (failures) { puts("odd local initializer failure"); exit(9); }
    puts("odd local initializers: ok");
    exit(0);
}
int main(void) { run_fixture(); return 10; }
`;
const sourceManifestBytes = await readFile(join(native, 'SOURCE.json'));
const sourceManifest = JSON.parse(sourceManifestBytes);
const emWorkerGitPath = 'tests/wasm/em-int-host.mjs';
const emWorkerPath = join(repo, emWorkerGitPath);
const emWorkerBytes = await readFile(emWorkerPath);
assert.deepEqual(emWorkerBytes, fromGit(emWorkerGitPath), 'existing EM worker must match pinned source');
const report = {schemaVersion: 1, status: 'running', source: revision,
    mode: packageArg === 'native-only' ? 'native-fixture-preflight' : 'native-and-wasm-fixture-replay',
    host: {node: process.version, platform: process.platform, arch: process.arch},
    fixture: {gitPath: sourcePath, ...record(fixtureBytes),
        derivation: {before: beforeName, after: afterName, occurrences: 1},
        compiledFixture: record(Buffer.from(fixture))},
    header: {gitPath: headerPath, ...record(headerBytes)},
    driver: record(Buffer.from(driver)),
    native: {directory: native, sourceManifest: {path: 'SOURCE.json', ...record(sourceManifestBytes)},
        driver: record(await readFile(join(native, 'bin/ack'))),
        emInterpreter: record(await readFile(join(native, 'lib/ack/em_int')))},
    emWorker: {gitPath: emWorkerGitPath, ...record(emWorkerBytes)},
    compilerTimeoutMs: 90000, runnerTimeoutMs: 30000, cells: [],
    limits: ['Focused initializer fixtures, not language-wide conformance.',
        'CP/M uses the packaged 8080 worker; EM44 uses the existing checked native/Wasm interpreters.',
        'The standard CP/M C exit path does not set the emulator BDOS108 exit-code extension. CP/M failure controls require exact failure output and normal runner exit0; EM44 also requires guest exit9.',
        'Native package provenance and complete inventory are separately audited in ../native-linux.']};
assert.equal(sourceManifest.repository, 'https://github.com/CrispStrobe/ack');
assert.equal(sourceManifest.revision, revision, 'native package source');
const tree = spawnSync('git', ['-C', repo, 'rev-parse', `${revision}^{tree}`], {encoding: 'utf8', timeout: 30000});
assert.equal(tree.status, 0);
assert.equal(sourceManifest.sourceTree, tree.stdout.trim(), 'native package source tree');
await mkdir(output, {recursive: true});
await writeFile(join(output, 'fixture.c'), fixture);
await writeFile(join(output, 'test.h'), headerBytes);
await writeFile(join(output, 'driver.c'), driver);
const checkpoint = () => writeFile(join(output, 'summary.json'), JSON.stringify(report, null, 2) + '\n');
await checkpoint();
let compiler, runner, emModuleURL, emWasm;
function command(program, args, cwd, timeout = 90000) {
    const result = spawnSync(program, args, {cwd, timeout, maxBuffer: 1024 * 1024,
        env: {...process.env, ACKDIR: native}, encoding: null});
    return {command: [program, ...args], timeoutMs: timeout, exitCode: result.status,
        signal: result.signal, error: result.error ? {code: result.error.code, message: result.error.message} : null,
        stdoutHex: (result.stdout || Buffer.alloc(0)).toString('hex'),
        stderrHex: (result.stderr || Buffer.alloc(0)).toString('hex')};
}
async function executeEm(bytes) {
    return await new Promise((resolveResult, rejectResult) => {
        const worker = new Worker(pathToFileURL(emWorkerPath), {workerData: {
            fixture: {image: bytes}, moduleURL: emModuleURL, wasm: emWasm},
            execArgv: [], stdout: true, stderr: true,
            resourceLimits: {maxOldGenerationSizeMb: 128, maxYoungGenerationSizeMb: 32, stackSizeMb: 8}});
        let settled = false, outputBytes = 0;
        const finish = async (result, error) => {
            if (settled) return;
            settled = true; clearTimeout(timer); await worker.terminate();
            if (error) rejectResult(error); else resolveResult(result);
        };
        const timer = setTimeout(() => void finish(null, new Error('EM44 worker timeout')), 30000);
        const capture = data => {
            outputBytes += data.length;
            if (outputBytes > 1024 * 1024) void finish(null, new Error('EM44 worker output limit'));
        };
        worker.stdout.on('data', capture); worker.stderr.on('data', capture);
        worker.on('message', data => void finish(data));
        worker.on('error', error => void finish(null, error));
        worker.on('exit', code => { if (!settled) void finish(null, new Error('EM44 worker exited: ' + code)); });
    });
}
try {
    if (packageArg !== 'native-only') {
        const packagePath = resolve(packageArg);
        const baseURL = pathToFileURL(packagePath + sep);
        const manifestBytes = await readFile(new URL('manifest.json', baseURL));
        const manifest = JSON.parse(manifestBytes);
        assert.equal(manifest.source.revision, revision);
        assert.equal(manifest.source.dirty, false);
        assert.deepEqual(manifest.source.changedPaths, []);
        assert.deepEqual((await readdir(baseURL)).sort(), ['manifest.json', ...manifest.files.map(x => x.path)].sort());
        for (const entry of manifest.files) {
            assert.match(entry.path, /^[A-Za-z0-9_][A-Za-z0-9_.-]*$/);
            assert.deepEqual(record(await readFile(new URL(entry.path, baseURL))),
                {bytes: entry.bytes, sha256: entry.sha256}, entry.path);
        }
        report.wasm = {directory: packagePath, manifest: record(manifestBytes), source: manifest.source,
            cpmRunnerModule: record(await readFile(new URL('cpmemu.wasm', baseURL))),
            emRunnerModule: record(await readFile(new URL('stage-em-int.wasm', baseURL)))};
        emModuleURL = new URL('stage-em-int.mjs', baseURL).href;
        emWasm = await readFile(new URL('stage-em-int.wasm', baseURL));
        compiler = (await import(new URL('ack.mjs', baseURL))).createCompiler({baseURL, timeoutMs: 90000});
        runner = (await import(new URL('cpm.mjs', baseURL))).createCpmRunner({baseURL, timeoutMs: 30000});
    }
    for (const target of ['cpm', 'em44']) {
        for (const optimize of [0, 1]) {
            for (const negative of optimize === 0 ? [false, true] : [false]) {
                const id = `${target}-O${optimize}-${negative ? 'false-expectation' : 'positive'}`;
                const directory = join(output, id);
                await mkdir(directory, {recursive: true});
                const text = negative ? fixture.replace('s9[8] == 9', 's9[8] == 8') : fixture;
                const files = {'fixture.c': text, 'test.h': headerBytes.toString('utf8'), 'driver.c': driver};
                for (const [name, content] of Object.entries(files)) await writeFile(join(directory, name), content);
                const expected = {exitCode: target === 'cpm' ? 0 : (negative ? 9 : 0),
                    driverRequestedExitCode: negative ? 9 : 0,
                    guestExitStatusAvailable: target !== 'cpm',
                    stdout: negative ? 'odd local initializer failure\n' : 'odd local initializers: ok\n'};
                const extension = target === 'cpm' ? '.com' : '.out';
                const nativeFile = 'native' + extension, hostedFile = 'hosted' + extension;
                const cell = {id, target, optimize, negativeControl: negative,
                    fixture: record(Buffer.from(text)), expected, status: 'running'};
                report.cells.push(cell); await checkpoint();
                cell.nativeCompile = command(join(native, 'bin/ack'), ['-m' + target, '-O' + optimize,
                    '-o', nativeFile, 'fixture.c', 'driver.c'], directory);
                assert.equal(cell.nativeCompile.exitCode, 0, id + ' native compile');
                assert.equal(cell.nativeCompile.error, null);
                const nativeBytes = await readFile(join(directory, nativeFile));
                assert(nativeBytes.length > 0);
                cell.nativeArtifact = {path: id + '/' + nativeFile, ...record(nativeBytes)};
                const binaries = [['native', nativeFile, nativeBytes]];
                if (compiler) {
                    const compiled = await compiler.compile({language: 'c', target, optimize,
                        files, entrypoints: ['fixture.c', 'driver.c'], output: hostedFile});
                    assert.equal(compiled.target, target);
                    assert(compiled.stages.every(x => x.exitCode === 0));
                    assert.deepEqual(Buffer.from(compiled.artifact), nativeBytes, id + ' native/Wasm bytes');
                    await writeFile(join(directory, hostedFile), compiled.artifact);
                    cell.hostedCompile = {stages: compiled.stages, diagnostics: compiled.diagnostics};
                    cell.hostedArtifact = {path: id + '/' + hostedFile, ...record(compiled.artifact)};
                    cell.byteComparison = 'passed';
                    binaries.push(['hosted', hostedFile, compiled.artifact]);
                }
                cell.executions = [];
                for (const [host, filename, bytes] of binaries) {
                    if (target === 'cpm' && runner) {
                        const result = await runner.run({artifact: bytes, maxSteps: 50000000, maxOutputBytes: 65536});
                        const stdout = Buffer.from(result.stdout).toString('utf8').replace(/\r\n/g, '\n');
                        const observation = {host, runner: 'packaged-8080-cpm-worker', status: 'failed',
                            exitCode: result.exitCode, stdoutHex: Buffer.from(result.stdout).toString('hex'),
                            stderrHex: Buffer.from(result.stderr).toString('hex'), steps: result.steps};
                        cell.executions.push(observation);
                        assert.equal(result.exitCode, expected.exitCode, id + ' CP/M runner termination');
                        assert.equal(stdout, expected.stdout, id + ' guest output');
                        assert.equal(result.stderr.length, 0);
                        observation.status = 'passed';
                    } else if (target === 'em44') {
                        let result, log;
                        if (host === 'native') {
                            await writeFile(join(directory, 'program.out'), bytes);
                            result = command(join(native, 'lib/ack/em_int'), ['program.out'], directory, 30000);
                            result.runner = 'native-checked-em-interpreter';
                            log = await readFile(join(directory, 'int.mess'));
                        } else {
                            const executed = await executeEm(bytes);
                            assert.equal(executed.aborted, false, id + ' EM abort');
                            assert.equal(executed.crash, null, id + ' EM crash');
                            result = {runner: 'packaged-checked-em-interpreter-worker', exitCode: executed.exitCode,
                                stdoutHex: Buffer.from(executed.stdout).toString('hex'),
                                stderrHex: Buffer.from(executed.stderr).toString('hex'), timeoutMs: 30000};
                            log = Buffer.from(executed.files['int.mess']);
                        }
                        const logFile = host + '-int.mess';
                        await writeFile(join(directory, logFile), log);
                        const observation = {host, status: 'failed', ...result,
                            interpreterLog: {path: id + '/' + logFile, ...record(log)}};
                        cell.executions.push(observation);
                        assert(!result.error, id + ' native EM execution');
                        assert.equal(result.exitCode, expected.exitCode, id + ' EM exit');
                        assert.equal(Buffer.from(result.stdoutHex, 'hex').toString('utf8'), expected.stdout);
                        assert.equal(result.stderrHex, '');
                        assert(!log.toString('utf8').includes('(Warning): Trap occurred'), id + ' EM trap');
                        observation.status = 'passed';
                    } else cell.executions.push({host, status: 'not-run', reason: 'packaged CP/M runner not supplied in native-only preflight'});
                }
                cell.status = 'passed'; await checkpoint();
            }
        }
    }
    report.status = 'passed';
} catch (error) {
    report.status = 'failed'; report.error = String(error.stack || error);
    throw error;
} finally {
    compiler?.dispose(); runner?.dispose(); await checkpoint();
}
console.log(JSON.stringify({status: report.status, mode: report.mode, cells: report.cells.length,
    artifactComparisons: report.cells.filter(x => x.byteComparison === 'passed').length,
    executionsPassed: report.cells.flatMap(x => x.executions || []).filter(x => x.status === 'passed').length,
    executionsNotRun: report.cells.flatMap(x => x.executions || []).filter(x => x.status === 'not-run').length}));
