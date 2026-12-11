/* Exercise the packaged Pascal Wasm stage itself, independently of the CP/M driver. */
import {createHash} from 'node:crypto';
import {mkdir, readFile, writeFile} from 'node:fs/promises';
import {resolve, sep} from 'node:path';
import {fileURLToPath, pathToFileURL} from 'node:url';
import {isMainThread, parentPort, Worker, workerData} from 'node:worker_threads';

const hash = bytes => createHash('sha256').update(bytes).digest('hex');
const HOST32 = '-Vw4.4i4.4l4.4p4.4f8.4S4.4';
const CPM16 = '-Vw2.2i2.2l4.2p2.2f8.2S2.2';
const CASES = [
  {
    // strict ISO: every value of the tag type needs a variant
    id: 'wide-variant-tag-32-strict', flags: [HOST32, '-s'], diagnostic: 'range of variant tag too wide',
    source: 'program p(output); type r = record case i: integer of 1: (a: integer) end; '
      + 'var x: ^r; begin new(x, 1) end.\n',
  },
  {
    // the default dialect keeps a wide tag's variants in a sparse list
    // (Pascal Wave 11) instead of a table of the whole range
    id: 'wide-variant-tag-32', flags: [HOST32], diagnostic: null,
    source: 'program p(output); type r = record case i: integer of 1: (a: integer) end; '
      + 'var x: ^r; begin new(x, 1); x^.a := 3; writeln(x^.a) end.\n',
  },
  {
    id: 'small-variant-cpm16', flags: [CPM16, '-B1024'], diagnostic: null,
    source: 'program p(output); type tag = (first, second); '
      + 'r = record case kind: tag of first: (a: integer); second: (b: integer) end; '
      + 'var x: ^r; begin new(x, first); x^.a := 7; writeln(x^.a); dispose(x, first) end.\n',
  },
  {
    id: 'non-ascii-bom-cpm16', flags: [CPM16, '-B1024'], diagnostic: 'garbage char',
    source: '\ufeffprogram p(output); begin end.\n',
  },
];

function require(condition, message) {
  if (!condition) throw new Error(message);
}

async function stage() {
  const {fixture, moduleURL, wasmBytes} = workerData;
  const started = performance.now();
  const stdout = [], stderr = [];
  let captured = 0, aborted = false, output = new Uint8Array();
  const capture = destination => byte => {
    if (byte === null || byte === undefined) return;
    require(++captured <= 65536, 'Pascal stage diagnostic limit exceeded');
    destination.push(byte);
  };
  const captureText = destination => text => {
    for (const byte of new TextEncoder().encode(String(text) + '\n')) capture(destination)(byte);
  };
  let exitCode = null, crash = null;
  try {
    const {default: factory} = await import(moduleURL);
    const module = await factory({
      noInitialRun: true, thisProgram: 'em_pc', wasmBinary: wasmBytes,
      stdin: () => null, stdout: capture(stdout), stderr: capture(stderr),
      print: captureText(stdout), printErr: captureText(stderr),
      onAbort() { aborted = true; },
      preRun: [instance => {
        instance.FS.mkdir('/work');
        instance.FS.chdir('/work');
        instance.FS.writeFile('input.p', new TextEncoder().encode(fixture.source));
      }],
    });
    try {
      exitCode = module.callMain([...fixture.flags, 'input.p', 'output.em']);
    } catch (error) {
      if (error?.name === 'ExitStatus' && Number.isInteger(error.status)) exitCode = error.status;
      else throw error;
    }
    if (module.FS.analyzePath('/work/output.em').exists) output = module.FS.readFile('/work/output.em');
  } catch (error) {
    crash = {name: error.name || 'Error', message: error.message || String(error)};
  }
  parentPort.postMessage({exitCode, aborted, crash,
    stdout: new TextDecoder().decode(Uint8Array.from(stdout)),
    stderr: new TextDecoder().decode(Uint8Array.from(stderr)),
    elapsedMs: performance.now() - started, output});
}

async function boundedStage(data, timeoutMs) {
  return await new Promise(resolveResult => {
    const worker = new Worker(new URL(import.meta.url), {workerData: data, execArgv: [], stdout: true, stderr: true});
    let settled = false, workerStdout = '', workerStderr = '';
    const finish = async result => {
      if (settled) return;
      settled = true;
      clearTimeout(timer);
      await worker.terminate();
      resolveResult({...result, workerStdout, workerStderr});
    };
    const timer = setTimeout(() => void finish({timedOut: true, exitCode: null}), timeoutMs);
    worker.stdout.on('data', bytes => { workerStdout = (workerStdout + bytes.toString()).slice(-65536); });
    worker.stderr.on('data', bytes => { workerStderr = (workerStderr + bytes.toString()).slice(-65536); });
    worker.on('message', result => void finish({timedOut: false, ...result}));
    worker.on('error', error => void finish({timedOut: false, exitCode: null,
      crash: {name: error.name, message: error.message}}));
    worker.on('exit', code => {
      if (!settled) void finish({timedOut: false, exitCode: null,
        crash: {name: 'WorkerExit', message: `Worker exited without a stage result (${code})`}});
    });
  });
}

async function main() {
  const args = {};
  for (let i = 2; i < process.argv.length; i += 2) {
    require(['--package', '--output', '--timeout-ms'].includes(process.argv[i])
      && process.argv[i + 1] && !Object.hasOwn(args, process.argv[i]),
    'usage: node tests/wasm/pascal-host.mjs --package DIR --output DIR [--timeout-ms 15000]');
    args[process.argv[i]] = process.argv[i + 1];
  }
  require(args['--package'] && args['--output'], '--package and --output are required');
  const packagePath = resolve(args['--package']);
  const outputPath = resolve(args['--output']);
  require(outputPath !== packagePath && !outputPath.startsWith(packagePath + sep),
    'The output directory must be outside the compiler package');
  const timeoutMs = Number(args['--timeout-ms'] ?? 15000);
  require(Number.isInteger(timeoutMs) && timeoutMs > 0 && timeoutMs <= 120000, 'Invalid worker timeout');
  await mkdir(outputPath, {recursive: true});
  const report = {schemaVersion: 1, status: 'failed',
    scope: 'Packaged wasm32 Pascal frontend to EM only; no added public compiler target or executable/runtime qualification',
    engine: {name: 'node', version: process.version, platform: process.platform, arch: process.arch},
    timeoutMs, cases: []};
  const inputs = new Map();
  try {
    const manifestBytes = await readFile(resolve(packagePath, 'manifest.json'));
    const manifest = JSON.parse(manifestBytes);
    inputs.set(resolve(packagePath, 'manifest.json'), hash(manifestBytes));
    report.manifestSha256 = hash(manifestBytes);
    report.compilerSource = manifest.source;
    require(manifest.schemaVersion === 1 && manifest.source && Array.isArray(manifest.files), 'Invalid package manifest');
    const stageFiles = manifest.stages?.['/ack/lib/ack/em_pc'];
    require(stageFiles?.module === 'stage-pc.mjs' && stageFiles?.wasm === 'stage-pc.wasm',
      'Manifest does not identify the expected packaged Pascal stage');
    report.assets = [];
    const bytesByName = new Map();
    for (const name of [stageFiles.module, stageFiles.wasm]) {
      const entries = manifest.files.filter(file => file.path === name);
      require(entries.length === 1, 'Missing/duplicate manifest asset: ' + name);
      const bytes = await readFile(resolve(packagePath, name));
      const actual = {path: name, bytes: bytes.byteLength, sha256: hash(bytes)};
      require(entries[0].bytes === actual.bytes && entries[0].sha256 === actual.sha256,
        'Package asset differs from its manifest: ' + name);
      report.assets.push(actual);
      inputs.set(resolve(packagePath, name), actual.sha256);
      bytesByName.set(name, bytes);
    }
    const harnessPath = fileURLToPath(import.meta.url);
    report.harnessSha256 = hash(await readFile(harnessPath));
    inputs.set(harnessPath, report.harnessSha256);
    let failed = false;
    for (const fixture of CASES) {
      const result = await boundedStage({fixture,
        moduleURL: pathToFileURL(resolve(packagePath, stageFiles.module)).href,
        wasmBytes: bytesByName.get(stageFiles.wasm)}, timeoutMs);
      const {output, ...execution} = result;
      const diagnostics = (result.stdout || '') + (result.stderr || '')
        + (result.workerStdout || '') + (result.workerStderr || '');
      const healthy = !result.timedOut && !result.aborted && !result.crash
        && Number.isInteger(result.exitCode)
        && !/out of memory|aborted|unreachable|runtimeerror|internal error/i.test(diagnostics);
      const passed = healthy && (fixture.diagnostic
        ? result.exitCode !== 0 && diagnostics.includes(fixture.diagnostic)
        : result.exitCode === 0 && diagnostics === '' && output?.byteLength > 0);
      const cell = {id: fixture.id, source: fixture.source,
        sourceSha256: hash(fixture.source), command: ['em_pc', ...fixture.flags, 'input.p', 'output.em'],
        expected: fixture.diagnostic ? {exit: 'nonzero', diagnostic: fixture.diagnostic} : {exit: 0, nonemptyEM: true},
        status: passed ? 'passed' : 'failed', execution};
      if (output?.byteLength) {
        const filename = fixture.id + '.em';
        await writeFile(resolve(outputPath, filename), output);
        cell.artifact = {path: filename, bytes: output.byteLength, sha256: hash(output)};
      }
      report.cases.push(cell);
      if (!passed) failed = true;
    }
    for (const [path, expected] of inputs) require(hash(await readFile(path)) === expected,
      'Qualification input changed during execution: ' + path);
    require(!failed, 'A packaged Pascal frontend control failed; inspect qualification.json');
    report.status = 'passed';
  } catch (error) {
    report.error = {name: error.name, message: error.message};
  }
  await writeFile(resolve(outputPath, 'qualification.json'), JSON.stringify(report, null, 2) + '\n');
  console.log(`Pascal Wasm host controls: ${report.status} (${report.cases.filter(cell => cell.status === 'passed').length}/${CASES.length})`);
  if (report.status !== 'passed') process.exitCode = 1;
}

if (isMainThread) await main();
else await stage();
