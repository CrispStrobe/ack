/* One bounded process per actual i51 Wasm stage invocation. */
import {readFile, writeFile} from 'node:fs/promises';
import {pathToFileURL} from 'node:url';

const config = JSON.parse(await readFile(process.argv[2], 'utf8'));
const {default: factory} = await import(pathToFileURL(config.module).href);
const input = await readFile(config.input);
const stdout = [], stderr = [];
let exitCode = null, aborted = false, crash = null;
function capture(destination, byte) {
    if (byte == null) return;
    if (stdout.length + stderr.length >= 8 * 1024 * 1024) throw new Error('Stage output limit exceeded');
    destination.push(byte);
}
try {
    const module = await factory({noInitialRun: true, thisProgram: 'i51-be',
        wasmBinary: await readFile(config.wasm),
        stdout: byte => capture(stdout, byte), stderr: byte => capture(stderr, byte),
        onAbort() { aborted = true; },
        preRun: [instance => {
            Object.assign(instance.ENV, config.env);
            instance.FS.mkdir('/work'); instance.FS.chdir('/work');
            instance.FS.writeFile('input.m', input);
        }],
    });
    try { exitCode = module.callMain([...(config.backendArguments || []), 'input.m']); }
    catch (error) {
        if (error?.name === 'ExitStatus' && Number.isInteger(error.status)) exitCode = error.status;
        else throw error;
    }
} catch (error) { crash = {name: error.name, message: error.message}; }
await writeFile(config.output + '.stdout.bin', Uint8Array.from(stdout));
await writeFile(config.output + '.stderr.bin', Uint8Array.from(stderr));
await writeFile(config.output + '.json', JSON.stringify({exitCode, aborted, crash}) + '\n');
