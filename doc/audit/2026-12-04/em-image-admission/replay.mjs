// This portable module runs in Node and in a browser served from localhost.
import {createCompiler} from './package/ack.mjs';
import {createEmRunner} from './candidate.mjs';

export async function check(read) {
    const baseURL = new URL('./package/', import.meta.url);
    const compiler = createCompiler({baseURL});
    const runner = createEmRunner({baseURL});
    const records = [];
    try {
        for (const width of [2, 4]) {
            const model = 'em' + width + width;
            const stem = width === 2 ? 'program22' : 'program';
            const fixture = await read(stem + '.e');
            const expected = await read(stem + '.stdout');
            for (const optimize of [0, 1]) {
                const {artifact} = await compiler.compile({
                    language: 'em', runtime: 'c', model, target: model, optimize,
                    files: {'program.e': fixture},
                });
                const digest = await crypto.subtle.digest('SHA-256', artifact);
                const sha = Array.from(new Uint8Array(digest), b => b.toString(16).padStart(2, '0')).join('');
                const header = new DataView(artifact.buffer, artifact.byteOffset, artifact.byteLength);
                if (header.getUint16(6, true) !== 3) throw new Error('unexpected linked image version');

                const future = Uint8Array.from(artifact);
                future[7] = 1;
                const unresolved = Uint8Array.from(artifact);
                unresolved[5] = 1;
                const short = artifact.subarray(0, 16 + 8 * width - 1);
                for (const [name, bad, expectedCode] of [
                    ['format/version-259', future, 'UNSUPPORTED_IMAGE_VERSION'],
                    ['unresolved-256', unresolved, 'INVALID_REQUEST'],
                    ['short-header', short, 'INVALID_REQUEST'],
                ]) {
                    const progress = [];
                    let code;
                    try {
                        await runner.run({artifact: bad}, {onProgress: event => progress.push(event.event)});
                    } catch (error) {
                        code = error.code;
                    }
                    if (code !== expectedCode || progress.length) throw new Error(model + ' ' + name);
                    records.push({model, optimize, name, code, progress});
                }

                const result = await runner.run({artifact});
                const stdout = new TextDecoder().decode(result.stdout);
                if (result.exitCode !== 42 || result.model !== model || result.stderr.length || stdout !== expected) {
                    throw new Error(model + ' guest result mismatch');
                }
                records.push({model, optimize, name: 'valid-after-three-refusals', sha,
                    bytes: artifact.length, stdout, exitCode: result.exitCode});
            }
        }
        return records;
    } finally {
        runner.dispose();
        compiler.dispose();
    }
}
