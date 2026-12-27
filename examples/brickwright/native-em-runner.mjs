/* Node/POSIX adapter for trusted, single-process EM22 and EM44 programs.
 * The guest retains host access even with a private working directory. */
import {spawn} from 'node:child_process';
import {lstat, mkdtemp, readdir, readFile, rm, writeFile} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {join, resolve} from 'node:path';
import {EM_FILE_NAME, EM_LIMITS, lineStopArguments, normalizeEmRequest} from '../../wasm/em.mjs';

function failure(code, message, details = {}) {
    return Object.assign(new Error(message), {code, ...details});
}

// util/int/io.c terminates both stops with SIGXCPU. Only decode the final
// interpreter diagnostics on that signal, keeping guest stderr byte-exact.
const budget = /em_int: instruction limit of (\d+) exceeded \((\d+) executed, next EM PC (\d+)\)\n$/;
const stop = /^em_int: line stop: event (\d+), instructions (\d+), line (-?\d+), frame (\d+), next EM PC (\d+), file (.*)$/;
const span = /^em_int: frame (locals|arguments): offset (-?\d+), length (\d+), hex ((?:[0-9a-f]{2}|\?\?)+|unavailable)$/;

function outputLimit() {
    return failure('OUTPUT_LIMIT', 'Native EM console limit exceeded');
}

function parseStop(text, request) {
    const lines = text.split('\n');
    const match = stop.exec(lines.shift());
    if (!match || !request || lines.pop() !== '') throw failure('HOST_ERROR', 'Unrecognized EM stop');
    const result = {events: Number(match[1]), instructionsExecuted: Number(match[2]),
        line: Number(match[3]), frame: Number(match[4]), nextPC: Number(match[5]),
        file: Buffer.from(match[6], 'latin1').toString()};
    for (const kind of ['locals', 'arguments']) {
        const window = request[kind];
        if (!window) continue;
        const row = span.exec(lines.shift());
        if (!row || row[1] !== kind || window.offset !== Number(row[2]) || window.length !== Number(row[3]) ||
            (row[4] !== 'unavailable' && row[4].length !== 2 * window.length)) {
            throw failure('HOST_ERROR', 'Unexpected EM frame span');
        }
        result[kind] = {offset: window.offset, length: window.length, hex: row[4] === 'unavailable' ? null : row[4]};
    }
    if (lines.length) throw failure('HOST_ERROR', 'Unexpected EM stop diagnostics');
    return result;
}

// Linux util/int/filequota.c enforces limits during execution. Recheck
// the complete directory before allocating any returned file contents.
async function snapshot(cwd) {
    const names = (await readdir(cwd)).filter(name => name !== 'program.out').sort();
    if (names.length > EM_LIMITS.files) throw failure('FILE_LIMIT', 'Too many guest files');
    let remaining = EM_LIMITS.fileBytes + EM_LIMITS.maximumOutputBytes;
    for (const name of names) {
        const file = await lstat(join(cwd, name));
        if (!EM_FILE_NAME.test(name) || name === 'int.mess' || name === 'int.core' ||
            !file.isFile() || file.nlink !== 1) {
            throw failure('FILE_PATH', 'Invalid native EM guest file');
        }
        remaining -= file.size;
        if (remaining < 0) throw failure('FILE_LIMIT', 'Guest files exceed 5 MiB');
    }
    const files = Object.create(null);
    for (const name of names) files[name] = await readFile(join(cwd, name));
    return files;
}

// Only trust a reply from an image-free process. A guest may itself exit
// with status 1 and print exactly the interpreter's bad-option diagnostic.
async function supportsFileLimits(child, stopChild) {
    let stdout = '', stderr = '';
    const capture = stream => bytes => {
        if (stdout.length + stderr.length + bytes.length > 256) {
            stopChild(failure('UNSUPPORTED_OPTION', 'Oversized native file-limit reply'));
            return;
        }
        if (stream === 'stdout') stdout += bytes.toString('latin1');
        else stderr += bytes.toString('latin1');
    };
    child.stdout.on('data', capture('stdout'));
    child.stderr.on('data', capture('stderr'));
    child.once('error', stopChild);
    const code = await new Promise(resolve => child.once('close', resolve));
    const bytes = EM_LIMITS.fileBytes + EM_LIMITS.maximumOutputBytes;
    if (code === 0 && !stderr && stdout === `ack-em-file-limits 1 ${EM_LIMITS.files} ${bytes}\n`) return true;
    // The original Linux quota implementation required an image even for
    // this invocation. Its usage error is distinct from an unknown flag.
    return code === 1 && !stdout &&
        stderr === 'em_int: bad option: --file-limits requires an image and the default diagnostics\n';
}

function decode(request, exitCode, signal, stdout, stderr, fileLimits) {
    let lineStop = null;
    let limit;
    if (signal === 'SIGXCPU') {
        // Latin-1 keeps diagnostic indices aligned with byte offsets in stderr.
        const text = stderr.toString('latin1');
        const quota = fileLimits && /em_int: (FILE_LIMIT|FILE_PATH): ([^\n]+)\n$/.exec(text);
        if (quota) {
            if (stdout.length + quota.index > request.maxOutputBytes) throw outputLimit();
            throw failure(quota[1], quota[2], {stdout, stderr: stderr.subarray(0, quota.index)});
        }
        limit = budget.exec(text);
        if (limit) {
            if (Number(limit[1]) !== request.instructionLimit || limit[1] !== limit[2]) {
                throw failure('HOST_ERROR', 'Unexpected EM instruction limit');
            }
            stderr = stderr.subarray(0, limit.index);
        } else {
            const index = text.lastIndexOf('em_int: line stop: event ');
            if (index < 0) throw failure('HOST_ERROR', 'Missing EM stop diagnostic', {stdout, stderr});
            lineStop = parseStop(text.slice(index), request.lineStop);
            stderr = stderr.subarray(0, index);
        }
    } else if (signal) {
        throw failure('HOST_ERROR', 'EM interpreter terminated with ' + signal, {stdout, stderr});
    }
    if (stdout.length + stderr.length > request.maxOutputBytes) throw outputLimit();
    if (limit) {
        throw failure('INSTRUCTION_LIMIT', 'EM instruction limit exceeded', {
            instructionsExecuted: Number(limit[2]), nextPC: Number(limit[3]), stdout, stderr
        });
    }
    return {model: request.model, exitCode, lineStop, stdout, stderr};
}

export function createNativeEmRunner(interpreter, {fileLimits = false} = {}) {
    if (typeof fileLimits !== 'boolean') throw failure('INVALID_REQUEST', 'fileLimits must be a boolean');
    if (fileLimits && process.platform !== 'linux') {
        throw failure('UNSUPPORTED_OPTION', 'Native EM file limits require Linux');
    }
    if (process.platform === 'win32') throw failure('UNSUPPORTED_OPTION', 'Native replay requires POSIX signals');
    const executable = resolve(interpreter);
    let active = null;
    let disposed = false;
    return {
        async run(input, {signal, timeoutMs = EM_LIMITS.defaultTimeoutMs, onProgress, onStdout} = {}) {
            if (disposed) throw failure('DISPOSED', 'Native EM runner disposed');
            if (active) throw failure('BUSY', 'Native EM runner is busy');
            const request = normalizeEmRequest(input);
            if (!fileLimits && Object.keys(request.files).length) {
                throw failure('UNSUPPORTED_OPTION', 'Native file transport requires fileLimits');
            }
            if (Object.hasOwn(request.files, 'int.core')) throw failure('FILE_PATH', 'int.core is reserved');
            if (!Number.isFinite(timeoutMs) || timeoutMs <= 0 || timeoutMs > EM_LIMITS.maximumTimeoutMs ||
                (onProgress != null && typeof onProgress !== 'function') ||
                (onStdout != null && typeof onStdout !== 'function') ||
                (signal != null && !(signal instanceof AbortSignal))) {
                throw failure('INVALID_REQUEST', 'Invalid native replay options');
            }
            const args = [
                ...(fileLimits ? ['--file-limits'] : []),
                ...(request.instructionLimit ? ['-n' + request.instructionLimit] : []),
                ...lineStopArguments(request.lineStop),
                ...(request.clockMs === undefined ? [] : ['-T' + request.clockMs]),
                'program.out', ...request.args
            ];
            let child, cwd, error;
            const stopChild = reason => {
                if (error) return;
                error = reason || failure('HOST_ERROR', 'Native EM callback failed');
                child?.kill('SIGKILL');
            };
            const abort = () => stopChild(failure('ABORTED', 'EM execution cancelled', {name: 'AbortError'}));
            active = abort;
            const timer = setTimeout(() => stopChild(failure('TIMEOUT', 'Native EM deadline exceeded')), timeoutMs);
            try {
                if (signal?.aborted) abort();
                else signal?.addEventListener('abort', abort, {once: true});
                if (error) throw error;
                cwd = await mkdtemp(join(tmpdir(), 'ack-replay-'));
                if (error) throw error;
                const spawnOptions = {cwd, argv0: 'em_int', env: {LANG: 'C'}};
                if (fileLimits) {
                    child = spawn(executable, ['--file-limits'], {...spawnOptions, stdio: ['ignore', 'pipe', 'pipe']});
                    const supported = await supportsFileLimits(child, stopChild);
                    child = null;
                    if (error) throw error;
                    if (!supported) throw failure('UNSUPPORTED_OPTION', 'Incompatible native EM file limits');
                }
                await writeFile(join(cwd, 'program.out'), request.artifact);
                for (const [name, data] of Object.entries(request.files)) {
                    if (error) throw error;
                    await writeFile(join(cwd, name), data, {flag: 'wx'});
                }
                if (error) throw error;
                child = spawn(executable, args, spawnOptions);
                const stdout = [], stderr = [];
                // Allow bounded space for the stop and two hex dumps on stderr.
                // Charge guest bytes after stripping that suffix on SIGXCPU.
                const reserve = fileLimits || request.lineStop || request.instructionLimit ? 2048 : 0;
                let outputBytes = 0;
                let stdoutBytes = 0;
                const capture = destination => bytes => {
                    if (error) return;
                    outputBytes += bytes.length;
                    if (destination === stdout) stdoutBytes += bytes.length;
                    if (stdoutBytes > request.maxOutputBytes || outputBytes > request.maxOutputBytes + reserve) {
                        stopChild(outputLimit());
                        return;
                    }
                    destination.push(bytes);
                    if (destination === stdout && onStdout) {
                        try { onStdout(Uint8Array.from(bytes)); } catch (reason) { stopChild(reason); }
                    }
                };
                child.stdout.on('data', capture(stdout));
                child.stderr.on('data', capture(stderr));
                child.stdin.on('error', reason => {
                    if (reason.code !== 'EPIPE') stopChild(reason);
                });
                child.on('error', reason => { error ??= reason; });
                child.once('spawn', () => {
                    try { onProgress?.({event: 'start', stage: 'em_int'}); } catch (reason) { stopChild(reason); }
                });
                child.stdin.end(request.stdin);
                // Even on abort, wait for the process and its pipes before
                // releasing the working directory or accepting another run.
                const [code, killed] = await new Promise(resolve => {
                    child.once('close', (code, killed) => resolve([code, killed]));
                });
                if (error) throw error;
                const result = decode(request, code, killed, Buffer.concat(stdout), Buffer.concat(stderr), fileLimits);
                if (fileLimits) result.files = await snapshot(cwd);
                if (error) throw error;
                return result;
            } finally {
                clearTimeout(timer);
                signal?.removeEventListener('abort', abort);
                try {
                    if (cwd) await rm(cwd, {recursive: true, force: true});
                } finally {
                    active = null;
                }
            }
        },
        dispose() {
            disposed = true;
            active?.();
        }
    };
}
