import assert from 'node:assert/strict';
import {spawnSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {mkdtemp, readFile, writeFile} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {join, resolve} from 'node:path';
import {pathToFileURL} from 'node:url';

const [packagePath, sdkPath, outputPath] = process.argv.slice(2).map(path => resolve(path));
const baseURL = pathToFileURL(packagePath + '/');
const {createCompiler, getCompilerCapabilities} = await import(new URL('ack.mjs', baseURL));
const {createEmRunner} = await import(new URL('em.mjs', baseURL));
const caps = await getCompilerCapabilities({baseURL});
assert.equal(caps.profile, 'external-em');
const compiler = createCompiler({baseURL});
const runner = createEmRunner({baseURL});
const rows = [];
try {
    for (const model of ['em22', 'em44']) {
        const cwd = await mkdtemp(join(tmpdir(), 'ack-reduced-driver-'));
        const file = model === 'em22' ? 'program22.e' : 'program.e';
        const source = await readFile(resolve('tests/external-em', file));
        const stdout = await readFile(resolve('tests/external-em', file.replace('.e', '.stdout')));
        await writeFile(join(cwd, file), source);
        const hashes = [];
        for (const optimize of [undefined, 0, 1]) {
            const result = await compiler.compile({language: 'em', model, target: model,
                runtime: 'c', files: {[file]: source}, ...(optimize === undefined ? {} : {optimize})});
            const optimizerStages = result.stages.filter(stage => stage.program.endsWith('/em_opt')).length;
            assert.equal(optimizerStages > 0, optimize === 1);
            // Omission and bare -O select the independent native reference paths.
            const native = spawnSync(join(sdkPath, 'bin/ack'),
                ['-m' + model, ...(optimize === 1 ? ['-O'] : []), '-.c', file, '-o', 'native.out'],
                {cwd, env: {...process.env, ACKDIR: sdkPath}, encoding: 'utf8'});
            assert.equal(native.status, 0, native.stderr);
            const bytes = Buffer.from(result.artifact);
            assert.deepEqual(bytes, await readFile(join(cwd, 'native.out')));
            const run = await runner.run({artifact: result.artifact});
            assert.equal(run.exitCode, 42);
            assert.deepEqual(Buffer.from(run.stdout), stdout);
            assert.equal(run.stderr.length, 0);
            const sha256 = createHash('sha256').update(bytes).digest('hex');
            hashes.push(sha256);
            rows.push({model, optimization: optimize ?? 'default', optimizerStages, sha256, exitCode: run.exitCode});
        }
        assert.equal(hashes[0], hashes[1]);
        assert.notEqual(hashes[1], hashes[2]);
    }
    await writeFile(outputPath, JSON.stringify(rows, null, 2) + '\n');
    console.log('Six pure-EM driver and execution checks passed in the reduced distribution.');
} finally {
    compiler.dispose();
    runner.dispose();
}
