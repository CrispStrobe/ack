/* Node/POSIX adapter for trusted, single-process EM22 and EM44 programs.
 * The guest retains host access even with a private working directory. */
import {spawn} from 'node:child_process';
import {mkdtemp, rm, writeFile} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {join, resolve} from 'node:path';
import {EM_LIMITS, lineStopArguments, normalizeEmRequest} from '../../wasm/em.mjs';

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

function decode(request, exitCode, signal, stdout, stderr) {
    let lineStop = null;
    let limit;
    if (signal === 'SIGXCPU') {
        // Latin-1 keeps diagnostic indices aligned with byte offsets in stderr.
        const text = stderr.toString('latin1');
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

export function createNativeEmRunner(interpreter) {
    if (process.platform === 'win32') throw failure('UNSUPPORTED_OPTION', 'Native replay requires POSIX signals');
    const executable = resolve(interpreter);
    let active = null;
    let disposed = false;
    return {
        async run(input, {signal, timeoutMs = EM_LIMITS.defaultTimeoutMs, onProgress, onStdout} = {}) {
            if (disposed) throw failure('DISPOSED', 'Native EM runner disposed');
            if (active) throw failure('BUSY', 'Native EM runner is busy');
            const request = normalizeEmRequest(input);
            if (Object.keys(request.files).length) throw failure('UNSUPPORTED_OPTION', 'Native replay has no file transport');
            if (!Number.isFinite(timeoutMs) || timeoutMs <= 0 || timeoutMs > EM_LIMITS.maximumTimeoutMs ||
                (onProgress != null && typeof onProgress !== 'function') ||
                (onStdout != null && typeof onStdout !== 'function') ||
                (signal != null && !(signal instanceof AbortSignal))) {
                throw failure('INVALID_REQUEST', 'Invalid native replay options');
            }
            const args = [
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
                await writeFile(join(cwd, 'program.out'), request.artifact);
                if (error) throw error;
                child = spawn(executable, args, {cwd, argv0: 'em_int', env: {LANG: 'C'}});
                const stdout = [], stderr = [];
                // Allow bounded space for the stop and two hex dumps on stderr.
                // Charge guest bytes after stripping that suffix on SIGXCPU.
                const reserve = request.lineStop || request.instructionLimit ? 2048 : 0;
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
                return decode(request, code, killed, Buffer.concat(stdout), Buffer.concat(stderr));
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
