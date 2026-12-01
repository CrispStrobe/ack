/* Check the MINIX68k file format independently of the compiler pipeline. */
import {createHash} from 'node:crypto';
import {spawnSync} from 'node:child_process';
import {mkdir, readFile, rm, writeFile} from 'node:fs/promises';
import {resolve, sep} from 'node:path';
import {fileURLToPath, pathToFileURL} from 'node:url';
import {isMainThread, parentPort, Worker, workerData} from 'node:worker_threads';

const hash = bytes => createHash('sha256').update(bytes).digest('hex');
const require = (condition, message) => { if (!condition) throw new Error(message); };
const relocation = (section, address, type = 3, symbol = 0) => ({section, address, type, symbol});
const CASES = [
  {id: 'empty', relocs: [], relocationHex: '00000000'},
  {id: 'single', relocs: [relocation(0, 4)], relocationHex: '0000000400'},
  {id: 'sorted-sections', relocs: [relocation(2, 0), relocation(0, 4), relocation(1, 0)],
    relocationHex: '000000040c0400'},
  {id: 'filtered', relocs: [relocation(0, 4, 0x2003), relocation(0, 8, 3, 1)],
    relocationHex: '00000000'},
  // 65526 - 4 = 257 * 254 + 244: more bytes than the old 4 * count allocation.
  {id: 'large-gap', textSize: 65530, relocs: [relocation(0, 4), relocation(0, 65526)],
    relocationHex: '00000004' + '01'.repeat(257) + 'f400'},
  {id: 'zero-offset', relocs: [relocation(0, 0)], diagnostic: 'unrepresentable MINIX relocation offset'},
  {id: 'odd-offset', relocs: [relocation(0, 5)], diagnostic: 'unrepresentable MINIX relocation offset'},
  {id: 'duplicate-offset', relocs: [relocation(0, 4), relocation(0, 4)],
    diagnostic: 'unrepresentable MINIX relocation offset'},
  {id: 'non-long', relocs: [relocation(0, 4, 2)], diagnostic: 'MINIX relocation must address a 32-bit word'},
];

function fixtureBytes(fixture) {
  const textSize = fixture.textSize ?? 16;
  const payload = Buffer.concat([Buffer.alloc(textSize, 0x11), Buffer.alloc(4, 0x22), Buffer.alloc(4, 0x33)]);
  // ACK disk structures use little-endian 16/32-bit fields, not host structs.
  const head = Buffer.alloc(20);
  [0x0202, 0, 0, 4, fixture.relocs.length, 1].forEach((value, i) => head.writeUInt16LE(value, 2 * i));
  head.writeUInt32LE(payload.length, 12);
  const sections = Buffer.alloc(80);
  [[0, textSize, 100, textSize, 2], [textSize, 4, 100 + textSize, 4, 2],
    [textSize + 4, 4, 104 + textSize, 4, 2], [textSize + 8, 8, 108 + textSize, 0, 2]]
    .forEach((fields, i) => fields.forEach((value, j) => sections.writeUInt32LE(value, 20 * i + 4 * j)));
  const relocs = Buffer.alloc(10 * fixture.relocs.length);
  fixture.relocs.forEach((entry, i) => {
    relocs.writeUInt16LE(entry.type, 10 * i);
    relocs.writeUInt16LE(entry.section + 2, 10 * i + 2);
    relocs.writeUInt16LE(entry.symbol, 10 * i + 4);
    relocs.writeUInt32LE(entry.address, 10 * i + 6);
  });
  const input = Buffer.concat([head, sections, payload, relocs, Buffer.alloc(12)]);
  // Eight exact big-endian words: magic, 32-byte header, text+ROM, data,
  // BSS, entry, total memory rounded to 64 KiB, and no symbols.
  const header = Buffer.from(fixture.textSize
    ? '04100301000000200000fffe0000000400000008000000000002000000000000'
    : '0410030100000020000000140000000400000008000000000001000000000000', 'hex');
  const expected = fixture.diagnostic ? null
    : Buffer.concat([header, payload, Buffer.from(fixture.relocationHex, 'hex')]);
  return {input, expected};
}

async function stage() {
  const {moduleURL, wasmBytes, input} = workerData;
  const diagnostics = [];
  let exitCode = null, aborted = false, output = null, crash = null;
  const capture = byte => {
    if (byte === null || byte === undefined) return;
    require(diagnostics.length < 65536, 'MINIX converter diagnostic limit exceeded');
    diagnostics.push(byte);
  };
  const captureText = text => { for (const byte of Buffer.from(String(text) + '\n')) capture(byte); };
  try {
    const {default: factory} = await import(moduleURL);
    const module = await factory({
      noInitialRun: true, thisProgram: 'minix68k-cv', wasmBinary: wasmBytes,
      stdin: () => null, stdout: capture, stderr: capture,
      print: captureText, printErr: captureText, onAbort() { aborted = true; },
      preRun: [instance => {
        instance.FS.mkdir('/work');
        instance.FS.chdir('/work');
        instance.FS.writeFile('input.out', input);
      }],
    });
    try { exitCode = module.callMain(['input.out', 'output.out']); }
    catch (error) {
      if (error?.name === 'ExitStatus' && Number.isInteger(error.status)) exitCode = error.status;
      else throw error;
    }
    if (module.FS.analyzePath('/work/output.out').exists) output = module.FS.readFile('/work/output.out');
  } catch (error) { crash = {name: error.name, message: error.message || String(error)}; }
  parentPort.postMessage({exitCode, aborted, crash, output, diagnostics: Buffer.from(diagnostics).toString()});
}

async function boundedStage(data) {
  return await new Promise(resolveResult => {
    const worker = new Worker(new URL(import.meta.url), {workerData: data, execArgv: [], stdout: true, stderr: true});
    let settled = false;
    const finish = async result => {
      if (settled) return;
      settled = true;
      clearTimeout(timer);
      await worker.terminate();
      resolveResult(result);
    };
    const timer = setTimeout(() => void finish({exitCode: null, timedOut: true}), 15000);
    worker.stdout.resume();
    worker.stderr.resume();
    worker.on('message', result => void finish(result));
    worker.on('error', error => void finish({exitCode: null, crash: {name: error.name, message: error.message}}));
    worker.on('exit', code => {
      if (!settled) void finish({exitCode: null, crash: {name: 'WorkerExit', message: `Worker exited without a result (${code})`}});
    });
  });
}

function verdict(result, fixture, expected) {
  if (result.timedOut) return false;
  if (fixture.diagnostic) {
    // ACK's shared fatal() prints the diagnostic and aborts. Require that
    // specific rejection, rather than accepting an unrelated signal/trap.
    const fatalAbort = result.signal === 'SIGABRT'
      || (result.aborted && result.crash?.name === 'RuntimeError');
    return (fatalAbort || (Number.isInteger(result.exitCode) && result.exitCode !== 0 && !result.crash))
      && result.diagnostics?.includes('fatal: ' + fixture.diagnostic);
  }
  if (result.crash || result.aborted || result.signal) return false;
  return result.exitCode === 0 && result.output !== null && result.output !== undefined
    && Buffer.from(result.output).equals(expected);
}

async function main() {
  const args = {};
  for (let i = 2; i < process.argv.length; i += 2) {
    require(['--native-converter', '--package', '--output'].includes(process.argv[i])
      && process.argv[i + 1] && !Object.hasOwn(args, process.argv[i]),
    'usage: node tests/wasm/minix-converter.mjs --native-converter FILE --package DIR --output DIR');
    args[process.argv[i]] = process.argv[i + 1];
  }
  require(args['--native-converter'] && args['--package'] && args['--output'], 'All three arguments are required');
  const nativePath = resolve(args['--native-converter']);
  const packagePath = resolve(args['--package']);
  const outputPath = resolve(args['--output']);
  require(outputPath !== packagePath && !outputPath.startsWith(packagePath + sep), 'Output must be outside the package');
  await mkdir(outputPath, {recursive: true});
  const report = {schemaVersion: 1, status: 'failed', scope: 'MINIX68k converter file format and relocation encoding',
    engine: {name: 'node', version: process.version, platform: process.platform, arch: process.arch}, cases: []};
  const inputs = new Map();
  try {
    const manifestBytes = await readFile(resolve(packagePath, 'manifest.json'));
    const manifest = JSON.parse(manifestBytes);
    report.manifestSha256 = hash(manifestBytes);
    report.compilerSource = manifest.source;
    inputs.set(resolve(packagePath, 'manifest.json'), report.manifestSha256);
    require(manifest.schemaVersion === 1 && Array.isArray(manifest.files), 'Invalid package manifest');
    const files = manifest.stages?.['/ack/lib/ack/minix68k/cv'];
    require(files && /^[a-zA-Z0-9_-]+\.mjs$/.test(files.module)
      && /^[a-zA-Z0-9_-]+\.wasm$/.test(files.wasm), 'Package has no valid MINIX68k converter stage');
    const assets = {};
    report.assets = [];
    for (const name of [files.module, files.wasm]) {
      const entries = manifest.files.filter(entry => entry.path === name);
      const bytes = await readFile(resolve(packagePath, name));
      const actual = {path: name, bytes: bytes.length, sha256: hash(bytes)};
      require(entries.length === 1 && entries[0].bytes === actual.bytes && entries[0].sha256 === actual.sha256,
        'Package asset differs from its manifest: ' + name);
      report.assets.push(actual);
      inputs.set(resolve(packagePath, name), actual.sha256);
      assets[name] = bytes;
    }
    report.nativeConverterSha256 = hash(await readFile(nativePath));
    inputs.set(nativePath, report.nativeConverterSha256);
    const harnessPath = fileURLToPath(import.meta.url);
    report.harnessSha256 = hash(await readFile(harnessPath));
    inputs.set(harnessPath, report.harnessSha256);
    for (const fixture of CASES) {
      const {input, expected} = fixtureBytes(fixture);
      const casePath = resolve(outputPath, fixture.id);
      await mkdir(casePath, {recursive: true});
      const inputPath = resolve(casePath, 'input.out');
      const nativeOutputPath = resolve(casePath, 'native.out');
      await writeFile(inputPath, input);
      if (expected) await writeFile(resolve(casePath, 'expected.out'), expected);
      await rm(nativeOutputPath, {force: true});
      const child = spawnSync(nativePath, [inputPath, nativeOutputPath], {cwd: casePath, timeout: 15000, maxBuffer: 65536});
      const native = {exitCode: child.status, signal: child.signal,
        diagnostics: (child.stdout?.toString() || '') + (child.stderr?.toString() || ''),
        crash: child.error ? {name: child.error.name, message: child.error.message} : null,
        output: await readFile(nativeOutputPath).catch(error => { if (error.code === 'ENOENT') return null; throw error; })};
      const wasm = await boundedStage({input, wasmBytes: assets[files.wasm],
        moduleURL: pathToFileURL(resolve(packagePath, files.module)).href});
      const cell = {id: fixture.id, inputSha256: hash(input),
        expectedSha256: expected ? hash(expected) : null, expectedBytes: expected?.length ?? null,
        expectedDiagnostic: fixture.diagnostic ?? null};
      for (const [name, result] of Object.entries({native, wasm})) {
        const passed = verdict(result, fixture, expected);
        const {output, ...details} = result;
        if (output !== null && output !== undefined) await writeFile(resolve(casePath, name + '.out'), output);
        cell[name] = {...details, status: passed ? 'passed' : 'failed',
          bytes: output?.length ?? null, sha256: output ? hash(output) : null};
      }
      cell.status = cell.native.status === 'passed' && cell.wasm.status === 'passed' ? 'passed' : 'failed';
      report.cases.push(cell);
      console.log(`${fixture.id}: native ${cell.native.status}, Wasm ${cell.wasm.status}`);
    }
    for (const [path, originalHash] of inputs) require(hash(await readFile(path)) === originalHash,
      'Qualification input changed during the run: ' + path);
    if (report.cases.every(cell => cell.status === 'passed')) report.status = 'passed';
  } catch (error) { report.error = {name: error.name, message: error.message}; }
  await writeFile(resolve(outputPath, 'qualification.json'), JSON.stringify(report, null, 2) + '\n');
  console.log(`MINIX68k converter controls: ${report.status}`);
  if (report.status !== 'passed') process.exitCode = 1;
}

if (isMainThread) await main();
else await stage();
