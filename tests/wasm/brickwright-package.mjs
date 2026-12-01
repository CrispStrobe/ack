import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {readFile, readdir} from 'node:fs/promises';
import {resolve, sep} from 'node:path';
import {pathToFileURL} from 'node:url';

const [path, revision] = process.argv.slice(2);
assert.ok(path && /^[a-f0-9]{40}$/.test(revision), 'Expected a package directory and complete source revision');
const baseURL = pathToFileURL(resolve(path) + sep);
const manifest = JSON.parse(await readFile(new URL('manifest.json', baseURL), 'utf8'));
assert.equal(manifest.source.repository.replace(/\.git$/, ''), 'https://github.com/CrispStrobe/ack');
assert.equal(manifest.source.revision, revision);
assert.equal(manifest.source.dirty, false);
assert.deepEqual(manifest.source.changedPaths, []);
assert.deepEqual((await readdir(baseURL)).sort(), ['manifest.json', ...manifest.files.map(file => file.path)].sort());
for (const file of manifest.files) {
    assert.match(file.path, /^[A-Za-z0-9_][A-Za-z0-9_.-]*$/);
    const bytes = await readFile(new URL(file.path, baseURL));
    assert.equal(bytes.length, file.bytes, file.path);
    assert.equal(createHash('sha256').update(bytes).digest('hex'), file.sha256, file.path);
}

const targets = {cpm: '.com', msdos86: '.com', z80bench: '.bin', msdos386: '.exe', pc86: '.img',
    stc12: '.ihx', stc15: '.ihx', stc15w: '.ihx', stc89: '.ihx'};
for (const [target, extension] of Object.entries(targets)) {
    assert.equal(manifest.capabilities.targetDetails[target]?.extension, extension, target);
}
const {createCompiler} = await import(new URL('ack.mjs', baseURL));
const {createCpmRunner} = await import(new URL('cpm.mjs', baseURL));
const compiler = createCompiler({baseURL, timeoutMs: 90000});
const runner = createCpmRunner({baseURL});
const examples = {
    c: ['main.c', '#include <stdio.h>\nint main(void) { puts("ACK offline"); return 0; }\n'],
    pascal: ['main.pas', "program smoke(output); begin writeln('ACK offline') end.\n"],
    modula2: ['main.mod', "MODULE smoke; FROM InOut IMPORT WriteString, WriteLn; BEGIN WriteString('ACK offline'); WriteLn END smoke.\n"],
    basic: ['main.bas', '10 PRINT "ACK offline"\n20 END\n']
};
try {
    for (const [language, [entry, source]] of Object.entries(examples)) {
        const {target, artifact} = await compiler.compile({language, target: 'cpm', files: {[entry]: source},
            entrypoints: [entry], output: 'program.com', optimize: 1});
        assert.equal(target, 'cpm');
        const result = await runner.run({artifact});
        assert.equal(result.exitCode, 0, language);
        assert.equal(new TextDecoder().decode(result.stdout).trim(), 'ACK offline', language);
        console.log(`Offline CP/M ${language} passed`);
    }
} finally {
    compiler.dispose();
    runner.dispose();
}
