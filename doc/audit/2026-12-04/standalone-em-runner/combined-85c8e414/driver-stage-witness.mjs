import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {mkdir, readFile, writeFile} from 'node:fs/promises';
import {dirname, join} from 'node:path';
import {spawnSync} from 'node:child_process';
import {fileURLToPath, pathToFileURL} from 'node:url';
const root = dirname(fileURLToPath(import.meta.url));
const src = join(root, 'src');
const staging = join(src, '.obj/wasm/native/staging');
const packageURL = pathToFileURL(join(src, '.obj/wasm/package') + '/');
const {createCompiler} = await import(new URL('ack.mjs', packageURL));
const {createEmRunner} = await import(new URL('em.mjs', packageURL));
const compiler = createCompiler({baseURL: packageURL});
const runner = createEmRunner({baseURL: packageURL});
const sha256 = data => createHash('sha256').update(data).digest('hex');
const manifest = JSON.parse(await readFile(new URL('manifest.json', packageURL)));
const results = [];
try {
    for (const model of ['em22','em44']) {
        for (const language of ['c','mixed']) {
            const mixed = language === 'mixed';
            const sources = mixed ? ['mixed' + model.slice(2) + '.e', 'mixed_c.c'] : ['integers.c'];
            const files = {};
            for (const name of sources) {
                files[name] = await readFile(join(src, mixed ? 'tests/external-em' : 'tests/wasm', name));
            }
            const expectedStatus = mixed ? 42 : 0;
            const expectedStdout = mixed ? 'mixed from C\n' : 'CP/M sum=21 factorial=720 wrap=' + (model === 'em22' ? '0' : '65536') + '\n';
            const images = [];
            for (const level of [0,1]) {
                const id = model + '-' + language + '-O' + level;
                const cwd = join(root,'stage-witness',id);
                await mkdir(cwd,{recursive:true});
                for (const [name,bytes] of Object.entries(files)) await writeFile(join(cwd,name),bytes);
                const env = {...process.env,ACKDIR:staging};
                const args = ['-v','-m'+model,'-O'+level, ...(mixed ? ['-.c'] : []), ...sources, '-o','native.out'];
                const compilation = spawnSync(join(staging,'bin/ack'),args,{cwd,env,timeout:30000});
                await writeFile(join(cwd,'native-compile.stdout'),compilation.stdout);
                await writeFile(join(cwd,'native-compile.stderr'),compilation.stderr);
                assert.equal(compilation.status,0,compilation.stderr.toString());
                const nativeStages = Buffer.concat([compilation.stdout,compilation.stderr]).toString().split('\n').map(x=>x.trim().split(/\s+/)[0]).filter(Boolean);
                assert.equal(nativeStages.filter(s=>s==='opt').length,level*sources.length);
                assert.ok(nativeStages.includes('asld'));
                const compileResult = await compiler.compile({
                    language: mixed?'em':'c', target:model, ...(mixed?{model,runtime:'c'}:{}),
                    optimize:level, files, entrypoints:sources,
                });
                const trace = compileResult.stages.map(({program,args,exitCode})=>({program,args,exitCode}));
                await writeFile(join(cwd,'wasm-stages.json'),JSON.stringify(trace,null,2)+'\n');
                assert.equal(trace.filter(s=>s.program.endsWith('/em_opt')).length,level*sources.length);
                assert.ok(trace.every(s=>s.exitCode===0));
                const nativeImage = await readFile(join(cwd,'native.out'));
                const wasmImage = Buffer.from(compileResult.artifact);
                await writeFile(join(cwd,'wasm.out'),wasmImage);
                assert.ok(wasmImage.equals(nativeImage),id+' native/Wasm bytes disagree');
                const execution = spawnSync(join(staging,'lib/ack/em_int'),['native.out'],{cwd,env,timeout:30000});
                await writeFile(join(cwd,'guest.stdout'),execution.stdout);
                await writeFile(join(cwd,'guest.stderr'),execution.stderr);
                assert.equal(execution.status,expectedStatus);
                assert.equal(execution.stdout.toString(),expectedStdout);
                assert.equal(execution.stderr.length,0);
                const hosted = await runner.run({artifact:wasmImage});
                assert.equal(hosted.exitCode,expectedStatus);
                assert.equal(Buffer.from(hosted.stdout).toString(),expectedStdout);
                assert.equal(hosted.stderr.length,0);
                assert.equal(Object.keys(hosted.files).length,0);
                const hash = sha256(wasmImage);
                images.push(hash);
                results.push({id,nativeDriverArguments:args,sourceHashes:Object.fromEntries(Object.entries(files).map(([k,v])=>[k,sha256(v)])),
                    nativeStages,wasmStages:trace.map(s=>s.program),nativeOptimizerVisits:nativeStages.filter(s=>s==='opt').length,
                    wasmOptimizerVisits:trace.filter(s=>s.program.endsWith('/em_opt')).length,artifactBytes:wasmImage.length,
                    nativeSha256:sha256(nativeImage),wasmSha256:hash,guestExit:expectedStatus,stdout:expectedStdout,stderr:''});
                console.log(id,level*sources.length,'optimizer visits each;',wasmImage.length,hash);
            }
            assert.notEqual(images[0],images[1],model+' '+language+' fixture must distinguish the optimizer');
        }
    }
    await writeFile(join(root,'stage-witness/qualification.json'),JSON.stringify({status:'passed',source:manifest.source,results},null,2)+'\n');
} finally {
    runner.dispose();
    compiler.dispose();
}
