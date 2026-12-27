import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {mkdtemp, readFile, readdir, rm, writeFile} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {join, resolve, sep} from 'node:path';
import {pathToFileURL} from 'node:url';
import {qualifyEater} from './eater65c02.mjs';
import {qualifyPackagedStdout} from './standalone-em-runner.mjs';

const [path, revision, emulator, sdk] = process.argv.slice(2);
assert.ok(path && /^[a-f0-9]{40}$/.test(revision) && emulator,
    'Expected a package directory, complete source revision, and emu8051-run path');
const baseURL = pathToFileURL(resolve(path) + sep);
const manifest = JSON.parse(await readFile(new URL('manifest.json', baseURL), 'utf8'));
assert.equal(manifest.source.repository.replace(/\.git$/, ''), 'https://github.com/CrispStrobe/ack');
assert.equal(manifest.source.revision, revision);
assert.equal(manifest.source.dirty, false);
assert.ok(!Object.hasOwn(manifest, 'testOnlyRuntimeOverride'), 'Test-only runtime in release package');
assert.deepEqual(manifest.source.changedPaths, []);
assert.deepEqual((await readdir(baseURL)).sort(), ['manifest.json', ...manifest.files.map(file => file.path)].sort());
for (const file of manifest.files) {
    assert.match(file.path, /^[A-Za-z0-9_][A-Za-z0-9_.-]*$/);
    const bytes = await readFile(new URL(file.path, baseURL));
    assert.equal(bytes.length, file.bytes, file.path);
    assert.equal(createHash('sha256').update(bytes).digest('hex'), file.sha256, file.path);
}

const i51Parts = {mcs51: 2, stc12: 0, stc15: 1, stc15w: 3, stc89: 2};
const targets = {cpm: '.com', msdos86: '.com', z80bench: '.bin', msdos386: '.exe', pc86: '.img', minix68k: '.out',
    eater65c02: '.rom', ...Object.fromEntries(Object.keys(i51Parts).map(part => [part, '.ihx']))};
for (const [target, extension] of Object.entries(targets)) {
    assert.equal(manifest.capabilities.targetDetails[target]?.extension, extension, target);
}
const filesystem = JSON.parse(await readFile(new URL(manifest.filesystem, baseURL), 'utf8'));
const dos386Stub = filesystem.files.find(file => file.path === '/ack/share/ack/msdos386/stub.exe');
assert.ok(dos386Stub, 'Missing the DOS386 loader stub');
// In the 16-bit realloc code, match MOV SS,[selector], MOV ESP,imm32, STI, PUSHA.
// The operand-size override and zero upper immediate keep the first push in bounds
// on DPMI hosts using a 32-bit stack. Ignore link-dependent offsets.
assert.match(Buffer.from(dos386Stub.data, 'base64').toString('latin1'),
    /\x8e\x16..\x66\xbc..\x00\x00\xfb\x60/s, 'DOS386 realloc must initialize the full ESP');
const {createCompiler, getCompilerCapabilities} = await import(new URL('ack.mjs', baseURL));
const {createCpmRunner} = await import(new URL('cpm.mjs', baseURL));
const caps = await getCompilerCapabilities({baseURL});
assert.equal(caps.targetDetails.em44.pascalConsoleProfile, 'classical-console-v1');
const compiler = createCompiler({baseURL, timeoutMs: 90000});
const runner = createCpmRunner({baseURL});
const examples = {
    c: ['main.c', '#include <stdio.h>\nint main(void) { puts("ACK offline"); return 0; }\n'],
    pascal: ['main.pas', "program smoke(output); begin writeln('ACK offline') end.\n"],
    modula2: ['main.mod', "MODULE smoke; FROM InOut IMPORT WriteString, WriteLn; BEGIN WriteString('ACK offline'); WriteLn END smoke.\n"],
    basic: ['main.bas', '10 PRINT "ACK offline"\n20 END\n']
};
const minixSource = `int execn(char *);
int execnl(char *, char *, ...);

int main(void) {
    int status = execn("/bin/true");
    return status + execnl("/bin/true", "true", (char *)0);
}
`;
const i51Source = `volatile int seed = 4;

static int total(int value) {
    volatile int saved = value;
    int rest;
    if (!value) return 0;
    rest = total(value - 1);
    return rest + saved;
}

int main(void) {
    return total(seed) == 10 ? 0 : 7;
}`;
const scratch = await mkdtemp(join(tmpdir(), 'ack-wasm-i51-'));
try {
    await qualifyEater(compiler, scratch, sdk);
    const stdout = await qualifyPackagedStdout(compiler, baseURL);
    console.log('Offline EM44 live stdout passed', JSON.stringify(stdout));
    for (const [language, [entry, source]] of Object.entries(examples)) {
        const {target, artifact} = await compiler.compile({language, target: 'cpm', files: {[entry]: source},
            entrypoints: [entry], output: 'program.com', optimize: 1});
        assert.equal(target, 'cpm');
        const result = await runner.run({artifact});
        assert.equal(result.exitCode, 0, language);
        assert.equal(new TextDecoder().decode(result.stdout).trim(), 'ACK offline', language);
        console.log(`Offline CP/M ${language} passed`);
    }
    for (const optimize of [0, 1]) {
        const {target, artifact} = await compiler.compile({language: 'c', target: 'minix68k',
            files: {'main.c': minixSource}, entrypoints: ['main.c'], output: 'program.out', optimize});
        assert.equal(target, 'minix68k');
        assert.ok(artifact.length > 0, 'MINIX68K execn and execnl link together');
        console.log(`Offline MINIX68K execn and execnl -O${optimize} passed`);
    }
    for (const [target, part] of Object.entries(i51Parts)) {
        for (const optimize of [0, 1]) {
            const binary = await compiler.compile({language: 'c', target, files: {'main.c': i51Source},
                entrypoints: ['main.c'], output: 'program.ihx', optimize});
            assert.equal(binary.target, target);
            const image = join(scratch, `${target}.ihx`);
            await writeFile(image, binary.artifact);
            const serial = execFileSync(resolve(emulator), ['-p', String(part), '-n', '10000000', image],
                {input: '', timeout: 30000, maxBuffer: 1024});
            assert.deepEqual(serial, Buffer.of(0), `${target} -O${optimize} must return zero over UART`);
            console.log(`Offline ${target} C -O${optimize} passed`);
        }
    }
} finally {
    compiler.dispose();
    runner.dispose();
    await rm(scratch, {recursive: true, force: true});
}
