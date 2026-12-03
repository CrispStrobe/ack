/* Internal worker runtime. The ACK driver owns stage selection and flags. */
const MAX_DIAGNOSTIC_BYTES = 64 * 1024;
const MAX_ARTIFACT_BYTES = 16 * 1024 * 1024;
const MAX_STAGES = 256;

async function readBytes(url, options = {}) {
  if (url.protocol === 'file:') {
    const { readFile } = await import('node:fs/promises');
    return new Uint8Array(await readFile(url, options));
  }
  const response = await fetch(url, options);
  if (!response.ok) throw new Error(`Cannot load ${url.pathname}: HTTP ${response.status}`);
  return new Uint8Array(await response.arrayBuffer());
}

async function readJSON(url, options) {
  return JSON.parse(new TextDecoder().decode(await readBytes(url, options)));
}

function manifestError(message) {
  return Object.assign(new Error(message), { name: 'PackageError', code: 'INVALID_PACKAGE' });
}

function exactKeys(value, keys) {
  return value !== null && typeof value === 'object' && !Array.isArray(value) &&
    Object.keys(value).length === keys.length && keys.every(key => Object.hasOwn(value, key));
}

function canonicalFilesystemEntries(entries) {
  if (!Array.isArray(entries)) throw manifestError('Missing compiler filesystem entries');
  const paths = new Set();
  for (const entry of entries) {
    const path = entry?.path;
    if (typeof path !== 'string' || !path.startsWith('/ack/') || /[\\\0]/.test(path) ||
        path.split('/').slice(1).some(part => part === '' || part === '.' || part === '..') || paths.has(path)) {
      throw manifestError('Noncanonical or duplicate compiler filesystem path');
    }
    paths.add(path);
  }
}

/** Validate actual source-bound descriptor payloads before installing them. */
export async function verifyDataModelFiles(filesystem, model) {
  if (filesystem?.schemaVersion !== 1) throw manifestError('Unsupported compiler filesystem bundle');
  canonicalFilesystemEntries(filesystem.files);
  if (!model) return; // Existing packages have no declared-layout extension.
  for (const [field, path] of [
    ['descriptor', '/ack/share/ack/descr/' + model.profile.slice(4, -8)],
    ['frontend', '/ack/share/ack/descr/fe'],
  ]) {
    const entry = filesystem.files.find(item => item.path === path);
    if (!entry || typeof entry.data !== 'string') throw manifestError('Missing declared data model descriptor');
    let bytes;
    try { bytes = decodeBase64(entry.data); }
    catch { throw manifestError('Invalid declared data model descriptor encoding'); }
    const digest = new Uint8Array(await globalThis.crypto.subtle.digest('SHA-256', bytes));
    const hex = [...digest].map(byte => byte.toString(16).padStart(2, '0')).join('');
    if (hex !== model[field].sha256) throw manifestError('Declared data model descriptor bytes differ from metadata');
  }
}

/** Declared default C layout. This is not a runtime or arithmetic-support claim. */
function dataModelContract(model, target, inventory) {
  const invalid = () => { throw manifestError('Invalid declared data model: ' + target); };
  const architectures = ['em22', 'em24', 'em44', 'i386', 'i51', 'i80', 'i86',
    'm68020', 'm68k2', 'mips', 'pdp', 'powerpc', 'vc4'];
  const typeWidths = {short: [2], int: [2, 4], long: [4], longLong: [8], pointer: [2, 4],
    float: [4], double: [4, 8], longDouble: [4, 8]};
  if (!exactKeys(model, ['schemaVersion', 'profile', 'architecture', 'em', 'c', 'descriptor', 'frontend']) ||
      model.schemaVersion !== 1 || model.profile !== 'ack-' + target + '-default' ||
      !architectures.includes(model.architecture) ||
      !exactKeys(model.em, ['wordBytes', 'pointerBytes']) ||
      ![2, 4].includes(model.em.wordBytes) || ![2, 4].includes(model.em.pointerBytes) ||
      model.em.pointerBytes < model.em.wordBytes || !exactKeys(model.c, Object.keys(typeWidths))) invalid();
  const emModel = {em22: [2, 2], em24: [2, 4], em44: [4, 4]}[model.architecture];
  if (emModel && (model.em.wordBytes !== emModel[0] || model.em.pointerBytes !== emModel[1])) invalid();
  const c = {};
  for (const [type, widths] of Object.entries(typeWidths)) {
    const layout = model.c[type];
    if (type === 'longLong' && layout === null) { c[type] = null; continue; }
    if (!exactKeys(layout, ['bytes', 'alignmentBytes']) || !widths.includes(layout.bytes) ||
        ![1, 2, 4, 8].includes(layout.alignmentBytes) || layout.alignmentBytes > layout.bytes ||
        layout.bytes % layout.alignmentBytes !== 0) invalid();
    c[type] = {bytes: layout.bytes, alignmentBytes: layout.alignmentBytes};
  }
  if (c.int.bytes !== model.em.wordBytes || c.pointer.bytes !== model.em.pointerBytes ||
      c.longDouble.bytes < c.double.bytes) invalid();
  const references = {};
  for (const [key, sourcePath, packagePath] of [
    ['descriptor', 'plat/' + target + '/descr', '/ack/share/ack/descr/' + target],
    ['frontend', 'lib/descr/fe', '/ack/share/ack/descr/fe'],
  ]) {
    const ref = model[key];
    if (!exactKeys(ref, ['path', 'sha256']) || ref.path !== sourcePath ||
        typeof ref.sha256 !== 'string' || !/^[a-f0-9]{64}$/.test(ref.sha256)) invalid();
    // The exported descriptors are unchanged source bytes. The manifest's
    // source identity separately binds the frontend table compiled into ack.
    const entries = inventory.filter(entry => entry?.path === packagePath);
    if (entries.length !== 1 || entries[0].sha256 !== ref.sha256 ||
        entries[0].nativeSha256 !== ref.sha256) invalid();
    references[key] = {path: ref.path, sha256: ref.sha256};
  }
  return {schemaVersion: 1, profile: model.profile, architecture: model.architecture,
    em: {...model.em}, c, ...references};
}

/** Validate package declarations without compiling or instantiating any stage. */
export function compilerCapabilities(manifest) {
  const caps = manifest?.capabilities;
  if (manifest?.schemaVersion !== 1 || !manifest.driver || !manifest.stages ||
      typeof manifest.stages !== 'object' || Array.isArray(manifest.stages) ||
      !Array.isArray(caps?.languages) || !caps.languages.length ||
      caps.languages.some(language => !['c', 'pascal', 'modula2', 'basic', 'fortran', 'occam', 'algol68'].includes(language)) ||
      new Set(caps.languages).size !== caps.languages.length ||
      !Array.isArray(caps.targets) || !caps.targets.length || caps.targets.length > 128 ||
      caps.targets.some(target => typeof target !== 'string' || !/^[a-z][a-z0-9_]{0,63}$/.test(target)) ||
      new Set(caps.targets).size !== caps.targets.length ||
      !Array.isArray(caps.optimization) || !caps.optimization.length ||
      caps.optimization.some(level => level !== 0 && level !== 1)) {
    throw manifestError('Unsupported compiler package capabilities');
  }
  // Existing CP/M packages remain readable. Additional targets always need
  // explicit output, resource and language declarations; no permissive default.
  const legacy = caps.targetDetails === undefined && caps.targets.length === 1 && caps.targets[0] === 'cpm';
  if (!legacy && (!caps.targetDetails || typeof caps.targetDetails !== 'object' ||
      Array.isArray(caps.targetDetails) ||
      Object.keys(caps.targetDetails).length !== caps.targets.length)) {
    throw manifestError('Compiler package omits target details');
  }
  const targetDetails = Object.create(null);
  const hasDataModels = Object.hasOwn(caps, 'dataModelSchemaVersion');
  if (hasDataModels && (caps.dataModelSchemaVersion !== 1 || legacy ||
      !Array.isArray(manifest.filesystemInventory))) {
    throw manifestError('Unsupported declared data model schema');
  }
  if (hasDataModels) canonicalFilesystemEntries(manifest.filesystemInventory);
  for (const target of caps.targets) {
    const detail = legacy ? {label: 'CP/M (Intel 8080)', languages: caps.languages,
      extension: '.com', optimization: caps.optimization, maxArtifactBytes: 64 * 1024,
      runner: manifest.runner?.target === 'cpm' ? 'cpm' : null,
      stages: Object.keys(manifest.stages)} : caps.targetDetails[target];
    if (!detail || typeof detail.label !== 'string' || !detail.label.length || detail.label.length > 120 ||
        !Array.isArray(detail.languages) || !detail.languages.length ||
        detail.languages.some(language => !caps.languages.includes(language)) ||
        new Set(detail.languages).size !== detail.languages.length ||
        typeof detail.extension !== 'string' || !/^\.[a-z0-9]{1,8}$/.test(detail.extension) ||
        !Array.isArray(detail.optimization) || !detail.optimization.length ||
        detail.optimization.some(level => !caps.optimization.includes(level)) ||
        !Number.isSafeInteger(detail.maxArtifactBytes) || detail.maxArtifactBytes <= 0 ||
        detail.maxArtifactBytes > MAX_ARTIFACT_BYTES ||
        !(detail.runner === null || (detail.runner === 'cpm' && target === 'cpm' && manifest.runner?.target === 'cpm')) ||
        (detail.note !== undefined && (typeof detail.note !== 'string' || detail.note.length > 1024)) ||
        (detail.languageProfiles !== undefined && (!detail.languageProfiles ||
          typeof detail.languageProfiles !== 'object' || Array.isArray(detail.languageProfiles) ||
          Object.entries(detail.languageProfiles).some(([language, profile]) =>
            !detail.languages.includes(language) ||
            !(profile === 'console' || (['c', 'pascal', 'modula2', 'basic', 'fortran', 'occam'].includes(language) && profile === 'integer') ||
              (language === 'pascal' && profile === 'compact-console'))))) ||
        !Array.isArray(detail.stages) || !detail.stages.length ||
        new Set(detail.stages).size !== detail.stages.length ||
        detail.stages.some(path => typeof path !== 'string' || !path.startsWith('/ack/') ||
          path.split('/').some(part => part === '..') || !Object.hasOwn(manifest.stages, path))) {
      throw manifestError('Invalid compiler target details: ' + target);
    }
    if (Object.hasOwn(detail, 'dataModel') !== hasDataModels) {
      throw manifestError('Compiler package omits or mixes declared data models');
    }
    targetDetails[target] = {
      label: detail.label, languages: [...detail.languages], extension: detail.extension,
      optimization: [...detail.optimization], maxArtifactBytes: detail.maxArtifactBytes,
      runner: detail.runner, stages: [...detail.stages],
      note: detail.note ?? '', languageProfiles: {...(detail.languageProfiles ?? {})},
      ...(hasDataModels ? {dataModel: dataModelContract(detail.dataModel, target, manifest.filesystemInventory)} : {}),
    };
  }
  const defaultTarget = caps.defaultTarget ?? (caps.targets.includes('cpm') ? 'cpm' : caps.targets[0]);
  if (!caps.targets.includes(defaultTarget)) throw manifestError('Invalid default compiler target');
  // Optional external-EM ingress declaration (doc/EXTERNAL-EM.md).
  let externalEm = null;
  if (caps.externalEm !== undefined) {
    const em = caps.externalEm;
    if (!em || typeof em !== 'object' || Array.isArray(em) ||
        JSON.stringify(Object.keys(em.models ?? {})) !== '["em44"]' ||
        em.models.em44?.word !== 4 || em.models.em44?.pointer !== 4 ||
        JSON.stringify(em.runtimes) !== '["c"]' ||
        !Array.isArray(em.targets) || !em.targets.length ||
        em.targets.some(target => !['em44', 'linux386'].includes(target) || !caps.targets.includes(target)) ||
        new Set(em.targets).size !== em.targets.length ||
        !Object.hasOwn(manifest.stages, '/ack/lib/ack/em_encode')) {
      throw manifestError('Invalid external EM capability');
    }
    if (hasDataModels && em.targets.some(target =>
      targetDetails[target].dataModel.em.wordBytes !== 4 ||
      targetDetails[target].dataModel.em.pointerBytes !== 4)) {
      throw manifestError('External EM capability conflicts with declared data model');
    }
    externalEm = {models: {em44: {word: 4, pointer: 4}}, runtimes: ['c'], targets: [...em.targets]};
  }
  return {...(hasDataModels ? {dataModelSchemaVersion: 1} : {}), languages: [...caps.languages], targets: [...caps.targets],
    optimization: [...caps.optimization], defaultTarget, targetDetails, externalEm};
}

export async function readCompilerCapabilities(base) {
  return compilerCapabilities(await readJSON(new URL('manifest.json', base)));
}

export async function readCompilerManifest(base, options) {
  const manifest = await readJSON(new URL('manifest.json', base), options);
  compilerCapabilities(manifest);
  return manifest;
}

export async function preloadCompilerResources(base, target, options) {
  const manifest = await readCompilerManifest(base, options);
  const capabilities = compilerCapabilities(manifest);
  if (!Object.hasOwn(capabilities.targetDetails, target)) {
    throw Object.assign(new Error('Compiler package does not support target ' + target),
      {name: 'CompileError', code: 'UNSUPPORTED_TARGET', target});
  }
  const detail = capabilities.targetDetails[target];
  const executables = [manifest.driver, ...detail.stages.map(path => manifest.stages[path])];
  const assets = new Set([manifest.filesystem,
    ...executables.flatMap(executable => [executable.module, executable.wasm])]);
  await Promise.all([...assets].map(async name => {
    // A preload warms the host's resource cache. Every compilation still owns
    // fresh worker/module state, and downloaded buffers need not be retained here.
    await readBytes(assetURL(name, base), options);
  }));
  return detail;
}

function compilationTarget(manifest, request) {
  const capabilities = compilerCapabilities(manifest);
  const target = request.target ?? 'cpm';
  if (!Object.hasOwn(capabilities.targetDetails, target)) {
    throw Object.assign(new Error('Compiler package does not support target ' + target),
      {name: 'CompileError', code: 'UNSUPPORTED_TARGET', target, language: request.language});
  }
  const detail = capabilities.targetDetails[target];
  if (request.language === 'em') {
    const em = capabilities.externalEm;
    if (!em || !em.targets.includes(target) || !Object.hasOwn(em.models, request.model) ||
        !em.runtimes.includes(request.runtime)) {
      throw Object.assign(new Error('Compiler package does not support external ' + request.model +
        ' EM with the ' + request.runtime + ' runtime on ' + target),
        {name: 'CompileError', code: 'UNSUPPORTED_LANGUAGE', target, language: request.language});
    }
  } else if (!detail.languages.includes(request.language)) {
    throw Object.assign(new Error('Compiler package does not support ' + request.language + ' on ' + target),
      {name: 'CompileError', code: 'UNSUPPORTED_LANGUAGE', target, language: request.language});
  }
  if (!detail.optimization.includes(request.optimize)) {
    throw Object.assign(new Error('Compiler package does not support optimization ' + request.optimize + ' on ' + target),
      {name: 'CompileError', code: 'UNSUPPORTED_OPTION', target, language: request.language});
  }
  const output = request.output ?? 'program' + detail.extension;
  if (typeof output !== 'string' || !/^[A-Za-z0-9_.-]+$/.test(output) || output.length > 240 ||
      !output.endsWith(detail.extension) ||
      Object.keys(request.files).some(path => path === output || path.startsWith(output + '/'))) {
    throw Object.assign(new Error('output must be a new ' + detail.extension + ' filename for ' + target),
      {name: 'TypeError', code: 'INVALID_REQUEST', target, language: request.language});
  }
  return {target, detail, output};
}

function assetURL(name, baseURL) {
  if (typeof name !== 'string' || !/^[A-Za-z0-9_.-]+$/.test(name) || name.startsWith('.')) {
    throw new Error('Invalid asset name in compiler manifest');
  }
  return new URL(name, baseURL);
}

async function loadExecutable(description, baseURL) {
  const [module, wasm] = await Promise.all([
    import(assetURL(description.module, baseURL).href),
    readBytes(assetURL(description.wasm, baseURL)),
  ]);
  if (typeof module.default !== 'function') throw new Error('Compiler module has no factory');
  return { factory: module.default, wasm };
}

function instantiate(executable, options) {
  let initialized = false;
  const instance = {
    ...options,
    noInitialRun: true,
    wasmBinary: executable.wasm,
    onRuntimeInitialized() {
      initialized = true;
    },
  };
  // Emscripten 4.0.23 wraps ES module factories in an async function even with
  // WASM_ASYNC_COMPILATION=0. With supplied bytes and no asynchronous imports,
  // it initializes the supplied Module object before returning that Promise.
  // Use the documented readiness callback, and fail if the pinned behavior
  // changes. Its instantiateWasm hook is asynchronous in this SDK, so omit it.
  const completion = executable.factory(instance);
  if (!initialized) {
    // Suppress a rejected initialization promise before reporting the failure.
    // On success, avoid queuing a reaction that retains this stage's memory
    // until the complete synchronous driver invocation yields to microtasks.
    if (completion && typeof completion.catch === 'function') completion.catch(() => {});
    throw new Error('Compiler module did not initialize synchronously from its supplied Wasm bytes');
  }
  return instance;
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

export function decodeBase64(data) {
  if (typeof Uint8Array.fromBase64 === 'function') return Uint8Array.fromBase64(data);
  const binary = atob(data);
  const bytes = new Uint8Array(binary.length);
  for (let index = 0; index < binary.length; index++) bytes[index] = binary.charCodeAt(index);
  return bytes;
}

function runMain(module, args) {
  try {
    const status = module.callMain(args);
    return Number.isInteger(status) ? status : 0;
  } catch (error) {
    // Some Emscripten exits are thrown rather than returned by callMain.
    if (error?.name === 'ExitStatus' && Number.isInteger(error.status)) return error.status;
    throw error;
  }
}

function waitStatus(exitCode) {
  return exitCode === 0 ? 0 : ((exitCode & 255) || 1) << 8;
}

export async function runCompilation(base, request, onProgress = () => {}) {
  const started = performance.now();
  const baseURL = new URL(base);
  const manifest = await readJSON(new URL('manifest.json', baseURL));
  const {target, detail, output: outputName} = compilationTarget(manifest, request);
  const [driverExecutable, stagePairs, filesystem] = await Promise.all([
    loadExecutable(manifest.driver, baseURL),
    Promise.all(detail.stages.map(async path =>
      [path, await loadExecutable(manifest.stages[path], baseURL)])),
    readJSON(assetURL(manifest.filesystem, baseURL)),
  ]);
  await verifyDataModelFiles(filesystem, detail.dataModel);
  const executables = new Map(stagePairs);
  const stdout = [];
  const stderr = [];
  const stages = [];
  const hostErrors = [];
  let diagnosticBytes = 0;
  const capture = destination => byte => {
    if (byte === null || byte === undefined) return;
    if (++diagnosticBytes > MAX_DIAGNOSTIC_BYTES) {
      throw Object.assign(new Error('Compiler diagnostics exceeded 64 KiB'), { code: 'DIAGNOSTIC_LIMIT' });
    }
    destination.push(byte);
  };
  let driver;

  const dispatch = (program, argv) => {
    const record = { program, args: [...argv], exitCode: 127, durationMs: 0 };
    stages.push(record);
    const stageStarted = performance.now();
    onProgress({ event: 'start', stage: program, index: stages.length - 1 });
    try {
      if (stages.length > MAX_STAGES) throw new Error('Compiler stage budget exceeded');
      const executable = executables.get(program);
      if (!executable) throw new Error(`Compiler stage is outside the selected target: ${program}`);
      const parentFS = driver.FS;
      const byte = new Uint8Array(1);
      const forward = fd => value => {
        if (value === null || value === undefined) return;
        byte[0] = value;
        parentFS.write(parentFS.getStream(fd), byte, 0, 1);
      };
      const child = instantiate(executable, {
        thisProgram: argv[0] || program,
        stdin() {
          return parentFS.read(parentFS.getStream(0), byte, 0, 1) ? byte[0] : null;
        },
        stdout: forward(1),
        stderr: forward(2),
        preRun: [module => {
          // Emscripten 4.0.23 PROXYFS omits dup handling. freopen() duplicates
          // a proxy descriptor and closes its original; sharing the same nfd
          // would close the duplicate as well. Duplicate the backing stream,
          // retaining its shared position exactly as the native descriptor does.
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
      record.durationMs = performance.now() - stageStarted;
      onProgress({ event: 'end', stage: program, index: stages.length - 1, exitCode: record.exitCode });
    }
    return waitStatus(record.exitCode);
  };

  driver = instantiate(driverExecutable, {
    thisProgram: 'ack',
    ackRunStage: dispatch,
    stdin: () => null,
    stdout: capture(stdout),
    stderr: capture(stderr),
    preRun: [module => {
      mkdirs(module.FS, '/ack');
      mkdirs(module.FS, '/work');
      for (const file of filesystem.files) {
        if (!file.path.startsWith('/ack/') || file.path.split('/').some(part => part === '..')) {
          throw new Error('Invalid compiler filesystem path');
        }
        putFile(module.FS, file.path, decodeBase64(file.data));
      }
      for (const [path, bytes] of Object.entries(request.files)) {
        putFile(module.FS, '/work/' + path, bytes);
      }
      module.FS.chdir('/work');
      module.ENV.ACKDIR = '/ack';
      module.ENV.TMPDIR = '/tmp';
    }],
  });
  let exitCode = 1;
  try {
    // The driver already runs in /work. Keep the caller's logical filenames:
    // Pascal embeds its source name, and C's __FILE__ must match the same
    // relative invocation used by the native compiler oracle.
    // External EM names its runtime explicitly: ACK otherwise selects startup
    // code and libraries only from a source-language suffix.
    exitCode = runMain(driver, ['-m' + target, '-O' + request.optimize,
      ...(request.language === 'em' ? ['-.' + request.runtime] : []),
      ...Object.entries(request.defines ?? {}).map(([name, value]) =>
        '-D' + name + (value === null ? '' : '=' + value)),
      ...request.entrypoints, '-o', outputName]);
  } catch (error) {
    hostErrors.push(error.message || String(error));
  }
  const decode = bytes => new TextDecoder().decode(new Uint8Array(bytes));
  const result = {
    target, language: request.language, filename: outputName,
    exitCode, stdout: decode(stdout), stderr: decode(stderr),
    stages, elapsedMs: performance.now() - started,
  };
  result.diagnostics = result.stdout + result.stderr +
    (hostErrors.length ? '\n' + hostErrors.join('\n') + '\n' : '');
  if (exitCode !== 0 || hostErrors.length) {
    throw Object.assign(new Error(result.diagnostics || `ACK exited with status ${exitCode}`),
      result, { name: 'CompileError', code: 'COMPILE_FAILED' });
  }
  const output = '/work/' + outputName;
  if (!driver.FS.analyzePath(output).exists) {
    throw Object.assign(new Error('ACK returned success without producing the requested artifact'),
      result, { name: 'CompileError', code: 'MISSING_ARTIFACT' });
  }
  const artifact = driver.FS.readFile(output);
  if (!artifact.length || artifact.byteLength > detail.maxArtifactBytes) {
    throw Object.assign(new Error(`${target} artifact is empty or exceeds ${detail.maxArtifactBytes} bytes`),
      result, { name: 'CompileError', code: 'ARTIFACT_LIMIT' });
  }
  return { ...result, artifact };
}
