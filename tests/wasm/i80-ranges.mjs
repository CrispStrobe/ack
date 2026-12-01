/* Public compiler/CP-M worker range checks, including real Pascal rejection.
 * CP/M warm boot does not carry a process exit status: both successful output
 * and Pascal's fatal range diagnostic exit the host emulator with code zero.
 * We therefore require the exact independent expected console bytes, and never
 * treat any exception, timeout, nonzero emulator exit, or arbitrary diagnostic
 * as an expected range failure.
 */
import {createHash} from 'node:crypto';
import {spawnSync} from 'node:child_process';
import {mkdir, readFile, readdir, writeFile} from 'node:fs/promises';
import {resolve, sep} from 'node:path';
import {fileURLToPath, pathToFileURL} from 'node:url';

const hash = bytes => createHash('sha256').update(bytes).digest('hex');
const values = [-32768, -3, -2, 0, 2, 3, 32767];
function require(condition, message) { if (!condition) throw new Error(message); }

function source(value) {
  // The historical Pascal frontend warns about the asymmetric minimum in a
  // constant expression. Produce that machine boundary through a parameter
  // instead, keeping frontend diagnostics and the actual range oracle strict.
  const expression = value === -32768 ? 'minimum(-32767)' : String(value);
  const helper = value === -32768
    ? 'function minimum(value: integer): integer;\nbegin minimum := value - 1 end;\n' : '';
  return `program ranges(output);
type small = -2..2;
procedure choose(value: integer);
var selected: small;
begin selected := value; writeln('RESULT ',selected:1) end;
${helper}begin choose(${expression}) end.
`;
}

function nativeCommand(program, args, cwd, env, timeout) {
  const result = spawnSync(program, args, {cwd, env, timeout, maxBuffer: 65536});
  return {program, args, timeoutMs: timeout, exitCode: result.status,
    signal: result.signal, error: result.error?.message,
    stdoutHex: (result.stdout ?? Buffer.alloc(0)).toString('hex'),
    stderrHex: (result.stderr ?? Buffer.alloc(0)).toString('hex')};
}

function executionMatches(result, expected) {
  return result.exitCode === 0 && !result.error && !result.signal &&
    result.stdoutHex === Buffer.from(expected).toString('hex') && result.stderrHex === '';
}

async function main() {
  const args = {};
  for (let i = 2; i < process.argv.length; i += 2) {
    const key = process.argv[i];
    require(['--package', '--staging', '--emu', '--output'].includes(key) &&
      process.argv[i + 1] && !Object.hasOwn(args, key),
    'usage: node tests/wasm/i80-ranges.mjs --package DIR --staging DIR --emu FILE --output DIR');
    args[key] = resolve(process.argv[i + 1]);
  }
  require(Object.keys(args).length === 4, 'All four paths are required');
  const packagePath = args['--package'], staging = args['--staging'], output = args['--output'];
  require(output !== packagePath && !output.startsWith(packagePath + sep) &&
    output !== staging && !output.startsWith(staging + sep), 'Use a separate fresh output directory');
  await mkdir(output); // Deliberately rejects an existing output, including stale artifacts.
  const inputs = new Map(), report = {schemaVersion: 1, status: 'failed',
    scope: 'Pascal CP/M compile parity and exact CPU execution through native and public Wasm hosts',
    oracle: 'Independent inclusive -2..2 comparison; exact result or fatal Pascal range diagnostic',
    engine: {node: process.version, platform: process.platform, arch: process.arch}, cells: []};
  const save = () => writeFile(resolve(output, 'qualification.json'), JSON.stringify(report, null, 2) + '\n');
  let compiler, runner;
  try {
    const remember = async path => {
      const bytes = await readFile(path); inputs.set(path, hash(bytes)); return bytes;
    };
    const manifestBytes = await remember(resolve(packagePath, 'manifest.json'));
    const manifest = JSON.parse(manifestBytes);
    report.manifestSha256 = hash(manifestBytes);
    report.compilerSource = manifest.source;
    require(manifest.schemaVersion === 1 && Array.isArray(manifest.files) && manifest.source,
      'Invalid package manifest');
    for (const entry of manifest.files) {
      require(typeof entry.path === 'string' && !entry.path.startsWith('/') &&
        !entry.path.split('/').some(part => !part || part === '.' || part === '..'), 'Invalid package path');
      const bytes = await remember(resolve(packagePath, entry.path));
      require(bytes.byteLength === entry.bytes && hash(bytes) === entry.sha256,
        'Package asset differs from manifest: ' + entry.path);
    }
    // Cover every installed native file, including startup, driver descriptions,
    // headers, compiler stages and libraries; the package has its own manifest.
    async function inventory(directory) {
      for (const entry of (await readdir(directory, {withFileTypes: true})).sort((a, b) => a.name.localeCompare(b.name))) {
        const path = resolve(directory, entry.name);
        if (entry.isDirectory()) await inventory(path);
        else if (entry.isFile()) await remember(path);
        else throw new Error('Unsupported native staging entry: ' + path);
      }
    }
    await inventory(staging);
    await remember(args['--emu']);
    await remember(fileURLToPath(import.meta.url));
    report.inputs = Object.fromEntries(inputs);
    const baseURL = pathToFileURL(packagePath + sep).href;
    const {createCompiler} = await import(new URL('ack.mjs', baseURL));
    const {createCpmRunner} = await import(new URL('cpm.mjs', baseURL));
    compiler = createCompiler({baseURL, timeoutMs: 30000});
    runner = createCpmRunner({baseURL, timeoutMs: 5000});
    for (const optimize of [0, 1]) for (const value of values) {
      const directory = resolve(output, `O${optimize}-value${value}`);
      await mkdir(directory);
      const contents = source(value), filename = 'ranges.p';
      await writeFile(resolve(directory, filename), contents);
      const inRange = value >= -2 && value <= 2;
      const expected = inRange ? `RESULT ${value}\r\n` : 'ranges.p, 5: range bound error\r\n';
      const cell = {value, optimize, inRange, sourceSha256: hash(contents),
        expectedExitCode: 0, expectedStdoutHex: Buffer.from(expected).toString('hex'), status: 'failed'};
      report.cells.push(cell);
      try {
        cell.nativeCompile = nativeCommand(resolve(staging, 'bin/ack'),
          ['-mcpm', '-O' + optimize, filename, '-o', 'program.com'], directory,
          {...process.env, ACKDIR: staging}, 30000);
        require(executionMatches(cell.nativeCompile, ''), 'Native compilation failed');
        const nativeBytes = await readFile(resolve(directory, 'program.com'));
        const compiled = await compiler.compile({language: 'pascal', target: 'cpm', optimize,
          files: {[filename]: contents}, entrypoints: [filename], output: 'program.com'});
        require(compiled.artifact instanceof Uint8Array && compiled.exitCode === 0 &&
          compiled.diagnostics === '' && compiled.stages?.every(stage => stage.exitCode === 0),
        'Wasm compilation failed or omitted successful stage results');
        require(compiled.stages.some(stage => stage.program === '/ack/lib/ack/cpm/ncg'),
          'Wasm compile omitted the repaired 8080 backend');
        cell.nativeArtifactSha256 = hash(nativeBytes);
        cell.wasmArtifactSha256 = hash(compiled.artifact);
        cell.artifactBytes = nativeBytes.length;
        cell.stages = compiled.stages;
        require(cell.nativeArtifactSha256 === cell.wasmArtifactSha256, 'Native/Wasm bytes differ');
        await writeFile(resolve(directory, 'hosted.com'), compiled.artifact);
        cell.nativeRun = nativeCommand(args['--emu'], [resolve(directory, 'program.com')], directory,
          process.env, 5000);
        require(executionMatches(cell.nativeRun, expected), 'Native CP/M output differs from signed-range oracle');
        const executed = await runner.run({artifact: compiled.artifact, maxSteps: 10000000, maxOutputBytes: 4096});
        cell.wasmRun = {exitCode: executed.exitCode, steps: executed.steps,
          stdoutHex: Buffer.from(executed.stdout).toString('hex'), stderrHex: Buffer.from(executed.stderr).toString('hex')};
        require(executionMatches(cell.wasmRun, expected), 'Wasm CP/M output differs from signed-range oracle');
        require(Object.keys(executed.files).length === 0, 'Unexpected CP/M drive side effects');
        cell.status = 'passed';
      } catch (error) {
        cell.error = {name: error.name, code: error.code, message: error.message, diagnostics: error.diagnostics};
      }
      await save();
      process.stdout.write(`Pascal range ${value} O${optimize}: ${cell.status}\n`);
    }
    for (const [path, original] of inputs) require(hash(await readFile(path)) === original,
      'Qualification input changed: ' + path);
    report.status = report.cells.length === values.length * 2 &&
      report.cells.every(cell => cell.status === 'passed') ? 'passed' : 'failed';
  } catch (error) {
    report.error = {name: error.name, message: error.message};
  } finally {
    compiler?.dispose(); runner?.dispose(); await save();
  }
  if (report.status !== 'passed') process.exitCode = 1;
}

await main();
