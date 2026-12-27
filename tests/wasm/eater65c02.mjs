// Exercise the compiler from the extracted archive without a Brickwright checkout.
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {readFile, writeFile} from 'node:fs/promises';
import {join, resolve} from 'node:path';
import {fileURLToPath} from 'node:url';

const tests = new URL('../../plat/eater65c02/tests/', import.meta.url);
const runner = fileURLToPath(new URL('py65_eater.py', tests));

export async function qualifyEater(compiler, cwd, sdk) {
    const fixtures = [
        ['c', 'main.c', new URL('cleanup.c', tests), 'cleanup ok\n'],
        ['pascal', 'main.pas', new URL('../targets/programs/pascal/hello48.p', import.meta.url), '48\n'],
    ];
    for (const [language, entry, path, expected] of fixtures) {
        const source = await readFile(path, 'utf8');
        if (sdk) await writeFile(join(cwd, entry), source);
        for (const optimize of [0, 1]) {
            const {target, artifact} = await compiler.compile({language, target: 'eater65c02',
                files: {[entry]: source}, entrypoints: [entry], output: 'program.rom', optimize});
            assert.equal(target, 'eater65c02');
            const boot = JSON.parse(execFileSync('python3', [runner], {input: artifact, timeout: 15000}));
            const label = `Offline Eater ${language} -O${optimize}`;
            assert.equal(boot.serialHex, Buffer.from(expected + '\x04').toString('hex'), label);
            if (sdk) {
                const rom = language + optimize + '.rom';
                execFileSync(resolve(sdk, 'bin/ack'), ['-meater65c02', '-O' + optimize, '-o', rom, entry],
                    {cwd, env: {...process.env, ACKDIR: resolve(sdk)}, timeout: 30000});
                assert.deepEqual(Buffer.from(artifact), await readFile(join(cwd, rom)), label + ' vs native');
            }
            const romSha256 = createHash('sha256').update(artifact).digest('hex');
            console.log(label, 'cold boot and reset passed', JSON.stringify({romSha256, ...boot}));
        }
    }
}
