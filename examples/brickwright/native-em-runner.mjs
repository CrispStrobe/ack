/* Native Node adapter for trusted, single-process EM22 and EM44 programs.
 * The guest retains host access even with a private working directory. */
import {spawn} from 'node:child_process';
import {createHash} from 'node:crypto';
import {constants} from 'node:fs';
import {access, lstat, mkdir, mkdtemp, open, readdir, readFile, rm, writeFile} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {dirname, join, resolve} from 'node:path';
import {EM_FILE_NAME, EM_LIMITS, EM_SESSION_CAPABILITIES, lineStopArguments, normalizeEmRequest} from '../../wasm/em.mjs';
import {supportsEmProfile} from '../../wasm/em-runtime.mjs';

function failure(code, message, details = {}) {
    return Object.assign(new Error(message), {code, ...details});
}

// Only strip a diagnostic when the process termination confirms a stop.
// Windows --stop-status in util/int/io.c tags the low byte even on normal
// exits, so an older interpreter rejecting the option cannot look successful.
const windows = process.platform === 'win32';
const exitTag = 0x1000;
const stopTag = 0x2000;
const quotaStatus = 125, budgetStatus = 152, lineStatus = 153;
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

// Validate before writing any input. The interpreter checks the same rules
// on guest paths. Windows device names also match with an extension.
function checkWindowsFiles(names) {
    const seen = new Set(['int.core', 'int.mess', 'program.out']);
    for (const name of names) {
        const key = name.toLowerCase();
        if (seen.has(key) || key.endsWith('.') || /^(con|nul|prn|aux|com[0-9]|lpt[0-9])(\.|$)/.test(key)) {
            throw failure('FILE_PATH', 'Invalid or duplicate Windows guest filename');
        }
        seen.add(key);
    }
}

// The interpreter enforces limits during execution. Recheck
// the complete directory before allocating any returned file contents.
async function snapshot(cwd) {
    const names = (await readdir(cwd)).filter(name => name !== 'program.out').sort();
    if (windows) checkWindowsFiles(names);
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

// Keep diagnostics from image-free probes separate from guest output.
async function readProbeReply(child, stopChild) {
    let stdout = '', stderr = '';
    const capture = stream => bytes => {
        if (stdout.length + stderr.length + bytes.length > 256) {
            stopChild(failure('UNSUPPORTED_OPTION', 'Oversized native EM capability reply'));
            return;
        }
        if (stream === 'stdout') stdout += bytes.toString('latin1');
        else stderr += bytes.toString('latin1');
    };
    child.stdout.on('data', capture('stdout'));
    child.stderr.on('data', capture('stderr'));
    child.once('error', stopChild);
    const code = await new Promise(resolve => child.once('close', resolve));
    return {code, stdout, stderr};
}

function supportsFileLimits({code, stdout, stderr}) {
    const bytes = EM_LIMITS.fileBytes + EM_LIMITS.maximumOutputBytes;
    if (code === 0 && !stderr && stdout === `ack-em-file-limits 1 ${EM_LIMITS.files} ${bytes}\n`) return true;
    // The original Linux quota implementation required an image even for
    // this invocation. Its usage error is distinct from an unknown flag.
    return !windows && code === 1 && !stdout &&
        stderr === 'em_int: bad option: --file-limits requires an image and the default diagnostics\n';
}

const clockOption = '--clock-capabilities';
function unknownClockOption({code, stdout, stderr}) {
    return code === 1 && !stdout && stderr === `em_int: bad option: ${clockOption}\n`;
}

function decode(request, exitCode, signal, stdout, stderr, fileLimits) {
    let lineStop = null;
    let limit;
    let stopped = signal === 'SIGXCPU';
    let reason;
    if (windows && !signal) {
        if (exitCode >= exitTag && exitCode <= exitTag + 255) {
            exitCode -= exitTag;
        } else if (exitCode === stopTag + budgetStatus || exitCode === stopTag + lineStatus ||
                   (fileLimits && exitCode === stopTag + quotaStatus)) {
            reason = exitCode - stopTag;
            stopped = true;
            exitCode = null;
        } else if (exitCode === 1 && stderr.toString() === 'em_int: bad option: --stop-status\n') {
            throw failure('UNSUPPORTED_OPTION', 'Windows replay requires em_int with --stop-status');
        } else {
            throw failure('HOST_ERROR', 'Unexpected Windows EM status ' + exitCode, {stdout, stderr});
        }
    }
    if (stopped) {
        // Latin-1 keeps diagnostic indices aligned with byte offsets in stderr.
        const text = stderr.toString('latin1');
        const quota = fileLimits && (!windows || reason === quotaStatus) &&
            /em_int: (FILE_LIMIT|FILE_PATH): ([^\n]+)\n$/.exec(text);
        if (quota) {
            if (stdout.length + quota.index > request.maxOutputBytes) throw outputLimit();
            throw failure(quota[1], quota[2], {stdout, stderr: stderr.subarray(0, quota.index)});
        }
        limit = (!windows || reason === budgetStatus) && budget.exec(text);
        if (limit) {
            if (Number(limit[1]) !== request.instructionLimit || limit[1] !== limit[2]) {
                throw failure('HOST_ERROR', 'Unexpected EM instruction limit');
            }
            stderr = stderr.subarray(0, limit.index);
        } else {
            const index = text.lastIndexOf('em_int: line stop: event ');
            if ((windows && reason !== lineStatus) || index < 0) {
                throw failure('HOST_ERROR', 'Missing EM stop diagnostic', {stdout, stderr});
            }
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

const digest = data => createHash('sha256').update(data).digest('hex');
const entry = windows ? 'bin/em_int.exe' : 'bin/em_int';

async function packageFile(path, maxBytes) {
    // Refuse links and special files before reading (including FIFOs).
    // Windows lacks O_NOFOLLOW. Check the directory entry, then verify the
    // bytes read from the handle against the pinned digest before use.
    if (windows && !(await lstat(path)).isFile()) {
        throw failure('PACKAGE_ERROR', 'Expected a regular native runner file');
    }
    const file = await open(path, windows ? constants.O_RDONLY :
        constants.O_RDONLY | constants.O_NOFOLLOW | constants.O_NONBLOCK);
    try {
        const stat = await file.stat();
        if (!stat.isFile() || stat.size > maxBytes) throw failure('PACKAGE_ERROR', 'Invalid native runner file');
        return await file.readFile();
    } finally {
        await file.close();
    }
}

async function verifiedInterpreter(executable, expected, model) {
    const root = dirname(dirname(executable));
    const host = process.platform === 'linux' && process.arch === 'x64' ? 'linux-x86_64' :
        process.platform === 'darwin' && process.arch === 'arm64' ? 'darwin-arm64' :
        windows && process.arch === 'x64' ? 'windows-x86_64' : null;
    try {
        const raw = await packageFile(join(root, 'RUNNER.json'), 64 * 1024);
        if (digest(raw) !== expected) throw failure('PACKAGE_MISMATCH', 'Native runner manifest changed');
        const manifest = JSON.parse(raw);
        if (manifest?.schemaVersion !== 1 || manifest.product !== 'ack-em-runner') {
            throw failure('PACKAGE_ERROR', 'Invalid native runner manifest');
        }
        const profile = manifest.runner;
        if (!host || manifest.host !== host || !supportsEmProfile(profile, model) ||
            profile.core !== 'em_int' || profile.entrypoint !== entry || executable !== join(root, entry) ||
            profile.instructionBudgetOption !== '-n<decimal>' ||
            (windows && profile.stopStatusOption !== '--stop-status')) {
            throw failure('UNSUPPORTED_RUNNER_PROFILE', 'Incompatible native EM runner profile');
        }
        if (windows) {
            for (const name of ['SOURCE.json', 'share/doc/ack/Copyright', 'share/doc/ack/SOURCE.txt']) {
                const expectedFile = manifest.files?.[name];
                const data = await packageFile(join(root, name), 64 * 1024);
                if (expectedFile?.bytes !== data.length || expectedFile.sha256 !== digest(data)) {
                    throw failure('PACKAGE_ERROR', 'Changed Windows runner file: ' + name);
                }
            }
        }
        const asset = manifest.files?.[entry];
        if (!Number.isSafeInteger(asset?.bytes) || asset.bytes <= 0) {
            throw failure('PACKAGE_ERROR', 'Missing native interpreter metadata');
        }
        await access(executable, constants.X_OK);
        const bytes = await packageFile(executable, asset.bytes);
        if (bytes.length !== asset.bytes || digest(bytes) !== asset.sha256) {
            throw failure('PACKAGE_ERROR', 'Native interpreter size or SHA-256 mismatch');
        }
        return {bytes, executableSha256: asset.sha256};
    } catch (error) {
        if (['PACKAGE_MISMATCH', 'UNSUPPORTED_RUNNER_PROFILE', 'PACKAGE_ERROR'].includes(error.code)) throw error;
        throw failure('PACKAGE_ERROR', 'Cannot read native EM runner package', {cause: error});
    }
}

export function createNativeEmRunner(interpreter, {fileLimits = false, expectedManifestSha256} = {}) {
    if (expectedManifestSha256 !== undefined && (typeof expectedManifestSha256 !== 'string' ||
        !/^[0-9a-f]{64}$/.test(expectedManifestSha256))) {
        throw failure('INVALID_REQUEST', 'expectedManifestSha256 must be a lowercase SHA-256 digest');
    }
    if (typeof fileLimits !== 'boolean') throw failure('INVALID_REQUEST', 'fileLimits must be a boolean');
    if (fileLimits && !windows && process.platform !== 'linux') {
        throw failure('UNSUPPORTED_OPTION', 'Native EM file limits require Linux or Windows');
    }
    const path = resolve(interpreter);
    let active = null;
    let disposed = false;
    async function execute(input, {signal, timeoutMs = EM_LIMITS.defaultTimeoutMs, onProgress, onStdout}, probeModel) {
        if (disposed) throw failure('DISPOSED', 'Native EM runner disposed');
        if (active) throw failure('BUSY', 'Native EM runner is busy');
        if (probeModel !== undefined && probeModel !== 'em22' && probeModel !== 'em44') {
            throw failure('INVALID_REQUEST', 'Clock discovery requires em22 or em44');
        }
        const request = probeModel === undefined ? normalizeEmRequest(input) : {model: probeModel};
        const guest = probeModel === undefined;
        if (guest && !fileLimits && Object.keys(request.files).length) {
            throw failure('UNSUPPORTED_OPTION', 'Native file transport requires fileLimits');
        }
        if (guest && windows) checkWindowsFiles(Object.keys(request.files));
        if (guest && Object.hasOwn(request.files, 'int.core')) throw failure('FILE_PATH', 'int.core is reserved');
        if (!Number.isFinite(timeoutMs) || timeoutMs <= 0 || timeoutMs > EM_LIMITS.maximumTimeoutMs ||
            (onProgress != null && typeof onProgress !== 'function') ||
            (onStdout != null && typeof onStdout !== 'function') ||
            (signal != null && !(signal instanceof AbortSignal))) {
            throw failure('INVALID_REQUEST', 'Invalid native replay options');
        }
        let child, directory, error;
        const stopChild = reason => {
            if (error) return;
            error = reason || failure('HOST_ERROR', 'Native EM callback failed');
            if (child) {
                child.kill('SIGKILL');
                // Other open pipe ends must not delay the child's close event.
                child.stdin?.destroy();
                child.stdout.destroy();
                child.stderr.destroy();
            }
        };
        const abort = () => stopChild(failure('ABORTED', 'EM execution cancelled', {name: 'AbortError'}));
        active = abort;
        const timer = setTimeout(() => stopChild(failure('TIMEOUT', 'Native EM deadline exceeded')), timeoutMs);
        try {
            if (signal?.aborted) abort();
            else signal?.addEventListener('abort', abort, {once: true});
            if (error) throw error;
            const verified = expectedManifestSha256 === undefined ? null :
                await verifiedInterpreter(path, expectedManifestSha256, request.model);
            if (error) throw error;
            directory = await mkdtemp(join(tmpdir(), 'ack-replay-'));
            let cwd = directory, executable = path;
            if (verified) {
                // Run exactly the bytes checked above. Keep the executable
                // outside the guest directory and its file quota.
                executable = join(directory, windows ? 'em_int.exe' : 'em_int');
                await writeFile(executable, verified.bytes, {mode: 0o500, flag: 'wx'});
                cwd = join(directory, 'work');
                await mkdir(cwd);
            }
            if (error) throw error;
            const spawnOptions = {cwd, argv0: 'em_int', env: {LANG: 'C'}};
            if (windows) spawnOptions.env.SystemRoot = process.env.SystemRoot;
            const query = async args => {
                child = spawn(executable, args, {...spawnOptions, stdio: ['ignore', 'pipe', 'pipe']});
                const reply = await readProbeReply(child, stopChild);
                child = null;
                if (error) throw error;
                return reply;
            };
            if (!guest || request.clockMs !== undefined) {
                const reply = await query([clockOption]);
                const limit = EM_LIMITS.maximumClockMs;
                let supported = reply.code === 0 && !reply.stderr &&
                    reply.stdout === `ack-em-fixed-clock 1 ${limit}\n`;
                if (unknownClockOption(reply)) {
                    // An older interpreter accepts -T only if it reaches
                    // the second flag. That flag always stops before init.
                    supported = unknownClockOption(await query(['-T' + limit, clockOption]));
                }
                if (!guest) return supported;
                if (!supported) throw failure('UNSUPPORTED_OPTION', 'The native interpreter does not support a fixed guest clock');
            }
            if (fileLimits && !supportsFileLimits(await query(['--file-limits']))) {
                throw failure('UNSUPPORTED_OPTION', 'Incompatible native EM file limits');
            }
            await writeFile(join(cwd, 'program.out'), request.artifact);
            for (const [name, data] of Object.entries(request.files)) {
                if (error) throw error;
                await writeFile(join(cwd, name), data, {flag: 'wx'});
            }
            if (error) throw error;
            const args = [
                ...(windows ? ['--stop-status'] : []),
                ...(fileLimits ? ['--file-limits'] : []),
                ...(request.instructionLimit ? ['-n' + request.instructionLimit] : []),
                ...lineStopArguments(request.lineStop),
                ...(request.clockMs === undefined ? [] : ['-T' + request.clockMs]),
                'program.out', ...request.args
            ];
            child = spawn(executable, args, spawnOptions);
            const stdout = [], stderr = [];
            // Allow bounded space for the stop and two hex dumps on stderr.
            // Charge guest bytes after stripping a confirmed stop suffix.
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
            if (verified) {
                result.manifestSha256 = expectedManifestSha256;
                result.runner = {executableSha256: verified.executableSha256};
            }
            if (fileLimits) result.files = await snapshot(cwd);
            if (error) throw error;
            return result;
        } finally {
            clearTimeout(timer);
            signal?.removeEventListener('abort', abort);
            try {
                if (directory) await rm(directory, {recursive: true, force: true});
            } finally {
                active = null;
            }
        }
    }
    return {
        sessionCapabilities: Object.freeze({...EM_SESSION_CAPABILITIES,
            files: !fileLimits ? 'disabled' : windows ? 'windows-quota-probe' : 'linux-quota-probe'}),
        run(input, options = {}) {
            return execute(input, options);
        },
        probeClock(model, options = {}) {
            return execute(undefined, options, model ?? null);
        },
        dispose() {
            disposed = true;
            active?.();
        }
    };
}
