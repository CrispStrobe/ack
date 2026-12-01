/* ACK i51/z80bench compiler in WebAssembly (I51-PLAN M5.4).
 *
 *   import { createCompiler } from './ack-i51.mjs';
 *   const ack = await createCompiler();            // package beside this file
 *   const r = await ack.compile({ language: 'c', source, platform: 'stc12',
 *                                 defines: { DELAY: '100' } });
 *   // r: { success, hex (i51; '' for z80bench's raw .bin), base64, filename, bytes, errors[{line, message}],
 *   //      log, toolchain, platform, stages[], elapsedMs }
 *
 * The ACK driver runs as a Wasm module with the platform descr files; each
 * child process it starts (cpp, cem, em_opt, be/ncg, as, em_led, aslod)
 * reaches the host through sys_system() and runs in a fresh instance of the
 * matching stage module whose filesystem is proxied onto the driver's. So the
 * pipeline is exactly the native one; nothing here knows the stage order.
 *
 * Works in Node (>= 20) and browsers. Compilation is synchronous Wasm work;
 * run it in a Worker in a page (index.html does).
 */
const EXTENSIONS = { c: '.c', pascal: '.p', modula2: '.mod', basic: '.bas' };
const MAX_LOG_BYTES = 256 * 1024;
const isNode = typeof process === 'object' && process.versions?.node && typeof window === 'undefined';

async function readBytes(url) {
  if (url.protocol === 'file:') {
    const { readFile } = await import('node:fs/promises');
    return new Uint8Array(await readFile(url));
  }
  const response = await fetch(url);
  if (!response.ok) throw new Error(`Cannot load ${url.href}: HTTP ${response.status}`);
  return new Uint8Array(await response.arrayBuffer());
}

const readJSON = async url => JSON.parse(new TextDecoder().decode(await readBytes(url)));

function asset(name, base) {
  if (typeof name !== 'string' || !/^[A-Za-z0-9_.-]+$/.test(name) || name.startsWith('.')) {
    throw new Error('Invalid asset name in compiler manifest: ' + name);
  }
  return new URL(name, base);
}

function decodeBase64(text) {
  if (typeof Buffer === 'function') return new Uint8Array(Buffer.from(text, 'base64'));
  const binary = atob(text);
  return Uint8Array.from(binary, c => c.charCodeAt(0));
}

function encodeBase64(bytes) {
  if (typeof Buffer === 'function') return Buffer.from(bytes).toString('base64');
  let s = '';
  for (let i = 0; i < bytes.length; i += 0x8000) s += String.fromCharCode(...bytes.subarray(i, i + 0x8000));
  return btoa(s);
}

function mkdirs(FS, path) {
  let current = '';
  for (const part of path.split('/').filter(Boolean)) {
    current += '/' + part;
    if (!FS.analyzePath(current).exists) FS.mkdir(current);
  }
}

function putFile(FS, path, data) {
  mkdirs(FS, path.slice(0, path.lastIndexOf('/')));
  FS.writeFile(path, data);
}

function instantiate(executable, options) {
  let ready = false;
  const instance = {
    ...options,
    noInitialRun: true,
    wasmBinary: executable.wasm,
    onRuntimeInitialized() { ready = true; },
  };
  // Built with WASM_ASYNC_COMPILATION=0: given the bytes, the factory has
  // initialized the module before it returns (it still returns a Promise).
  // The driver calls stages synchronously from C, so this must hold.
  const completion = executable.factory(instance);
  if (!ready) {
    completion?.catch?.(() => {});
    throw new Error('Compiler module did not initialize synchronously');
  }
  return instance;
}

function runMain(module, args) {
  const saved = isNode ? process.exitCode : undefined;
  try {
    const status = module.callMain(args);
    return Number.isInteger(status) ? status : 0;
  } catch (error) {
    if (error?.name === 'ExitStatus' && Number.isInteger(error.status)) return error.status;
    throw error;
  } finally {
    // Emscripten's Node exit path sets process.exitCode; a stage's exit
    // status belongs to the compilation result, not to the host process.
    if (isNode) process.exitCode = saved;
  }
}

const waitStatus = code => (code === 0 ? 0 : (((code & 255) || 1) << 8));

/** ACK diagnostics: `"file.c", line 12: message` (front ends, as) or
 *  `file: message`. Only located lines become errors[]; all go to log. */
export function parseErrors(log, filename) {
  const errors = [];
  for (const line of log.split('\n')) {
    const m = /^"([^"]*)", line (\d+): (.*)$/.exec(line);
    if (m && !/^\(warning\)|^warning/i.test(m[3])) {
      errors.push({ line: Number(m[2]), message: m[3].trim(), file: m[1] });
    }
  }
  if (!errors.length) {
    const first = log.split('\n').find(l => l.trim() && !l.startsWith('(warning)'));
    if (first) errors.push({ line: 0, message: first.trim(), file: filename });
  }
  return errors;
}

export async function createCompiler({ baseURL = new URL('./', import.meta.url) } = {}) {
  const base = new URL(baseURL, import.meta.url);
  const manifest = await readJSON(new URL('manifest.json', base));
  if (manifest.schemaVersion !== 1 || manifest.kind !== 'ack-wasm-i51') {
    throw new Error('Not an ACK i51 compiler package');
  }
  const modules = new Map();     // module file -> {factory, wasm}
  const load = async description => {
    if (!modules.has(description.module)) {
      modules.set(description.module, (async () => {
        const [mod, wasm] = await Promise.all([
          import(asset(description.module, base).href),
          readBytes(asset(description.wasm, base)),
        ]);
        return { factory: mod.default, wasm };
      })());
    }
    return modules.get(description.module);
  };
  const filesystems = new Map();
  const loadFS = async key => {
    if (!filesystems.has(key)) {
      filesystems.set(key, readJSON(asset(manifest.filesystems[key], base)).then(fs =>
        fs.files.map(f => {
          if (!f.path.startsWith('/ack/') || f.path.includes('..')) throw new Error('Invalid package path');
          return [f.path, decodeBase64(f.data)];
        })));
    }
    return filesystems.get(key);
  };

  /** Fetch the modules and runtime files one platform needs (optional). */
  async function preload(platform) {
    if (!manifest.platforms.includes(platform)) throw new Error('Unknown platform ' + platform);
    const needed = [manifest.driver, ...Object.entries(manifest.stages)
      .filter(([p]) => !/\/lib\/ack\/[^/]+\/[^/]+$/.test(p) || p.includes(`/lib/ack/${platform}/`))
      .map(([, d]) => d)];
    await Promise.all([...needed.map(load), loadFS('common'), loadFS(platform)]);
  }

  async function compile(request) {
    const started = performance.now();
    const { source, language = 'c', platform = 'stc12', defines = {}, optimize = true } = request ?? {};
    const filename = request?.filename ?? 'main' + (EXTENSIONS[language] ?? '');
    // i51 platforms link to Intel HEX (aslod -x); z80bench to a raw image.
    const binary = platform === 'z80bench';
    const output = filename.replace(/\.[^.]*$/, '') + (binary ? '.bin' : '.ihx');
    const fail = message => ({
      success: false, hex: '', base64: '', filename: output, bytes: 0, toolchain: 'ack',
      platform, errors: [{ line: 0, message }], log: message, stages: [], elapsedMs: 0,
    });
    if (!EXTENSIONS[language]) return fail(`Unsupported language: ${language}`);
    if (!manifest.platforms.includes(platform)) return fail(`Unsupported platform: ${platform}`);
    if (typeof source !== 'string' && !(source instanceof Uint8Array)) return fail('source must be text');
    if (!/^[A-Za-z0-9_-]+\.[a-z]+$/.test(filename) || !filename.endsWith(EXTENSIONS[language])) {
      return fail('filename must be a plain name ending in ' + EXTENSIONS[language]);
    }
    const args = ['-m' + platform];
    if (optimize) args.push('-O');
    for (const [name, value] of Object.entries(defines ?? {})) {
      if (!/^[A-Za-z_][A-Za-z0-9_]*$/.test(name)) return fail('Invalid define name: ' + name);
      args.push(value === undefined || value === null || value === true ? `-D${name}` : `-D${name}=${value}`);
    }
    args.push('-o', output, filename);

    await preload(platform);
    const driverExe = await load(manifest.driver);
    const files = [...await loadFS('common'), ...await loadFS(platform)];
    const log = [];
    let logBytes = 0;
    const capture = byte => {
      if (byte === null || byte === undefined || ++logBytes > MAX_LOG_BYTES) return;
      log.push(byte);
    };
    const stages = [];
    const hostErrors = [];
    let driver;
    const dispatch = (program, argv) => {
      const record = { program, args: argv.slice(1), exitCode: 127, durationMs: 0 };
      stages.push(record);
      const t0 = performance.now();
      try {
        const description = manifest.stages[program];
        if (!description) throw new Error(`Compiler stage not in this package: ${program}`);
        // Every stage the driver may run for this platform was loaded by
        // preload(); the promise has settled, so read its value directly.
        const executable = modules.get(description.module)?.settled;
        if (!executable) throw new Error(`Stage module not loaded: ${description.module}`);
        const parentFS = driver.FS;
        const byte = new Uint8Array(1);
        const forward = fd => value => {
          if (value === null || value === undefined) return;
          byte[0] = value;
          parentFS.write(parentFS.getStream(fd), byte, 0, 1);
        };
        const child = instantiate(executable, {
          thisProgram: argv[0] || program,
          stdin() { return parentFS.read(parentFS.getStream(0), byte, 0, 1) ? byte[0] : null; },
          stdout: forward(1),
          stderr: forward(2),
          preRun: [module => {
            // PROXYFS lacks dup; freopen() (em_opt) needs a duplicate that
            // shares the file position (see doc/WASM-2026-11-30.md).
            module.PROXYFS.stream_ops.dup = stream => {
              stream.nfd = stream.node.mount.opts.fs.dupStream(stream.nfd);
            };
            for (const root of ['/ack', '/work', '/tmp']) {
              mkdirs(module.FS, root);
              module.FS.mount(module.PROXYFS, { root, fs: parentFS }, root);
            }
            module.FS.chdir(parentFS.cwd());
            module.ENV.ACKDIR = '/ack';
            module.ENV.TMPDIR = '/tmp';
          }],
        });
        record.exitCode = runMain(child, argv.slice(1));
      } catch (error) {
        hostErrors.push(error.message || String(error));
        record.error = error.message || String(error);
      } finally {
        record.durationMs = performance.now() - t0;
      }
      return waitStatus(record.exitCode);
    };
    // Resolve module promises to plain values for the synchronous dispatcher.
    for (const promise of modules.values()) {
      if (!promise.settled) promise.settled = await promise;
    }

    driver = instantiate(driverExe, {
      thisProgram: 'ack',
      ackRunStage: dispatch,
      stdin: () => null,
      stdout: capture,
      stderr: capture,
      preRun: [module => {
        mkdirs(module.FS, '/work');
        mkdirs(module.FS, '/tmp');
        for (const [path, data] of files) putFile(module.FS, path, data);
        putFile(module.FS, '/work/' + filename, source);
        module.FS.chdir('/work');
        module.ENV.ACKDIR = '/ack';
        module.ENV.TMPDIR = '/tmp';
      }],
    });
    let exitCode = 1;
    try {
      exitCode = runMain(driver, args);
    } catch (error) {
      hostErrors.push(error.message || String(error));
    }
    const text = new TextDecoder().decode(new Uint8Array(log)) +
      (hostErrors.length ? hostErrors.join('\n') + '\n' : '');
    const path = '/work/' + output;
    const produced = exitCode === 0 && !hostErrors.length && driver.FS.analyzePath(path).exists;
    const bytes = produced ? driver.FS.readFile(path) : new Uint8Array(0);
    const hex = binary ? '' : new TextDecoder().decode(bytes);
    return {
      success: produced && bytes.length > 0,
      hex, base64: produced ? encodeBase64(bytes) : '', filename: output, bytes: bytes.length,
      errors: produced ? [] : parseErrors(text, filename),
      log: text, toolchain: 'ack', platform, language, exitCode,
      stages, elapsedMs: performance.now() - started,
    };
  }

  return { compile, preload, manifest, platforms: manifest.platforms, languages: manifest.languages };
}

/** One-shot convenience: compile(request) with a package next to this file. */
let shared;
export async function compile(request, options) {
  shared ??= createCompiler(options);
  return (await shared).compile(request);
}
