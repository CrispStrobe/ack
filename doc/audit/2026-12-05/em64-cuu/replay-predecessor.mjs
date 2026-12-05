import { strict as assert } from 'node:assert';
import { createHash } from 'node:crypto';
import { readFile, writeFile } from 'node:fs/promises';
import { resolve } from 'node:path';
import { pathToFileURL } from 'node:url';
const hash = bytes => createHash('sha256').update(bytes).digest('hex');
const [packageDir, casesPath, afterPath, output] = process.argv.slice(2);
const baseURL = pathToFileURL(resolve(packageDir) + '/');
const manifestBytes = await readFile(new URL('manifest.json', baseURL));
const manifest = JSON.parse(manifestBytes);
const {createEmRunner} = await import(new URL('em.mjs', baseURL));
const runner = createEmRunner({baseURL});
const file = await readFile(casesPath), candidate = await readFile(afterPath);
const fixtures = JSON.parse(file).cases, after = JSON.parse(candidate);
assert.equal(after.status, 'passed');
const report = {status:'passed', source:manifest.source, assets:manifest.files,
    baselineManifestSha256:hash(manifestBytes), candidateSource:after.package.source,
    candidateManifestSha256:after.package.manifestSha256, candidateReportSha256:hash(candidate),
    inputCasesSha256:hash(file), engine:process.versions.node, cases:[]};
try {
    for (const model of ['em22','em44']) {
        for (const source of (model === 'em22' ? [2,4,8] : [4,8])) {
            for (const dest of (model === 'em22' ? [2,4,8] : [4,8])) {
                for (const route of ['plain','em_opt','em_opt2']) {
                    const name=model+'-cuu-'+source+'-to-'+dest+'-'+route;
                    const f=fixtures.find(f=>f.name===name);
                    assert(f,name);
                    const bytes=Buffer.from(f.artifactBase64,'base64');
                    const result=await runner.run({artifact:bytes,instructionLimit:10000000});
                    const error = new TextDecoder().decode(result.stderr);
                    const wasWide = source===8 || dest===8;
                    assert.equal(result.exitCode,wasWide?1:0,name);
                    assert.equal(result.stdout.length,0,name);
                    if(wasWide) {
                        assert.match(error,/Illegal instruction/);
                        assert.deepEqual(Object.keys(result.files),['int.core']);
                    } else {
                        assert.equal(error,'');
                        assert.deepEqual(Object.keys(result.files),[]);
                    }
                    const actualHash=hash(bytes), newResult=after.engines.node.cases.find(c=>c.name===name);
                    assert.equal(actualHash,f.artifactSha256);
                    assert.equal(newResult.artifactSha256,actualHash);
                    assert.equal(newResult.exitCode,0);
                    assert.equal(newResult.status,'passed');
                    report.cases.push({name,imageSha256:actualHash,predecessorExit:result.exitCode,
                        candidateExit:newResult.exitCode,predecessorDiagnostic:error.trim(),
                        predecessorFiles:Object.keys(result.files)});
                }
            }
        }
    }
} finally {runner.dispose();}
report.summary = {wideRefusedThenPassed:report.cases.filter(c=>c.predecessorExit===1).length,
    narrowPassedBoth:report.cases.filter(c=>c.predecessorExit===0).length};
await writeFile(output,JSON.stringify(report,null,2)+'\n');
console.log(report.summary);
