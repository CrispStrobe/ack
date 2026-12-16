/* Observe declared C layouts through the packaged compiler's real frontend.
 *
 * node tests/wasm/data-model-live.mjs --package DIR [--output REPORT.json]
 *     [--targets cpm,em24,linux386]
 *
 * Every selected target is checked at -O0/-O1. Positive source must link;
 * a deliberately false sizeof(int) assertion must fail in the C frontend.
 * Check exact64 headers and reject wide literals on narrow default profiles.
 * This checks frontend layout and linking, not target execution or arithmetic.
 */
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {mkdir, readFile, rename, rm, writeFile} from 'node:fs/promises';
import {dirname, resolve, sep} from 'node:path';
import {pathToFileURL} from 'node:url';

const USAGE = 'usage: node data-model-live.mjs --package DIR [--output REPORT.json] [--targets cpm,em24,linux386]';
const FRONTEND = '/ack/lib/ack/em_cemcom.ansi';
const TIMEOUT_MS = 60000;
const WIDE_LITERAL = 'int main(void) { return 4294967297ULL == 0; }\n';
const TYPES = {short: 'short', int: 'int', long: 'long', longLong: 'long long',
  pointer: 'void *', float: 'float', double: 'double', longDouble: 'long double'};
const sha256 = bytes => createHash('sha256').update(bytes).digest('hex');

function parseArgs(argv) {
  const parsed = {};
  for (let index = 0; index < argv.length; index += 2) {
    const key = argv[index];
    assert(['--package', '--output', '--targets'].includes(key) && argv[index + 1] &&
      !argv[index + 1].startsWith('--') && !Object.hasOwn(parsed, key), USAGE);
    parsed[key] = argv[index + 1];
  }
  assert(parsed['--package'], USAGE);
  return parsed;
}

function fixture(model, negative = false) {
  const lines = ['/* Source-derived layout assertions; no target execution. */', '#include <inttypes.h>',
    'typedef char size_uint32_t[(sizeof(uint32_t) == 4) ? 1 : -1];'];
  if (model.c.longLong === null) {
    lines.push('#if defined(INT64_MAX) || defined(UINT64_MAX) || defined(PRId64) || defined(SCNu64)',
      '#error unexpected exact64 header macros', '#endif');
  } else {
    lines.push('#if !defined(INT64_MAX) || !defined(UINT64_MAX) || !defined(PRId64) || !defined(SCNu64)',
      '#error missing exact64 header macros', '#endif',
      'typedef char size_int64_t[(sizeof(int64_t) == 8) ? 1 : -1];',
      'typedef char size_uint64_t[(sizeof(uint64_t) == 8) ? 1 : -1];',
      'typedef char size_ull_literal[(sizeof(4294967297ULL) == 8) ? 1 : -1];');
  }
  for (const [name, spelling] of Object.entries(TYPES)) {
    const layout = model.c[name];
    if (name === 'longLong' && layout === null) continue;
    // Each declared member size is a multiple of its alignment, so the
    // enclosing struct's tail adds no extra padding after this member.
    lines.push(`struct layout_${name} { char pad; ${spelling} value; };`,
      `typedef char size_${name}[(sizeof(${spelling}) == ${layout.bytes}) ? 1 : -1];`,
      `typedef char align_${name}[((sizeof(struct layout_${name}) - sizeof(${spelling})) == ${layout.alignmentBytes}) ? 1 : -1];`);
  }
  if (negative) lines.push(
    `typedef char deliberate_wrong_int_size[(sizeof(int) == ${model.c.int.bytes + 1}) ? 1 : -1];`);
  lines.push('int main(void) { return 0; }', '');
  return lines.join('\n');
}

function observation(value) {
  const record = {};
  for (const key of ['name', 'code', 'message', 'target', 'language', 'filename',
    'exitCode', 'stdout', 'stderr', 'diagnostics', 'stages', 'elapsedMs']) {
    if (value[key] !== undefined) record[key] = value[key];
  }
  if (value.artifact instanceof Uint8Array) record.artifact = {
    bytes: value.artifact.byteLength, sha256: sha256(value.artifact),
    base64: Buffer.from(value.artifact).toString('base64'),
  };
  else if (Object.hasOwn(value, 'artifact')) record.artifact = value.artifact;
  return record;
}

function checkStages(value, target, detail) {
  assert.equal(value.target, target, 'compiler reported the wrong target');
  assert.equal(value.language, 'c', 'compiler reported the wrong language');
  assert(Array.isArray(value.stages) && value.stages.length > 0, 'missing compiler stage observations');
  assert(value.stages.every(stage => detail.stages.includes(stage.program)), 'stage outside selected target');
  assert(value.stages.every(stage => !Object.hasOwn(stage, 'error')), 'compiler stage host failure');
  const frontends = value.stages.filter(stage => stage.program === FRONTEND);
  assert.equal(frontends.length, 1, 'expected exactly one actual C frontend invocation');
  return frontends[0];
}

async function attempt(compiler, target, optimize, detail, source, refusal = null) {
  const record = {status: 'failed', source: {filename: 'layout.c', text: source,
    bytes: Buffer.byteLength(source), sha256: sha256(source)},
    request: {language: 'c', target, optimize, entrypoints: ['layout.c']}};
  try {
    let result;
    try {
      result = await compiler.compile({...record.request, files: {'layout.c': source}}, {timeoutMs: TIMEOUT_MS});
    } catch (error) {
      record.error = observation(error);
      if (!refusal) throw error;
      assert.equal(error.code, 'COMPILE_FAILED', 'negative control did not reach a compiler refusal');
      assert.equal(error.artifact, undefined, 'negative control returned artifact bytes');
      assert(Number.isInteger(error.exitCode) && error.exitCode > 0, 'negative control lacks nonzero driver status');
      const frontend = checkStages(error, target, detail);
      assert(Number.isInteger(frontend.exitCode) && frontend.exitCode > 0 && frontend.exitCode < 128,
        'negative control lacks a genuine nonzero C frontend status');
      assert(error.stages.every(stage => stage === frontend || stage.exitCode === 0),
        'negative control failed outside the C frontend');
      assert.match(error.diagnostics ?? '', refusal, 'negative control lacks the expected diagnostic');
      record.status = 'passed';
      return record;
    }
    record.result = observation(result);
    assert(!refusal, 'negative control unexpectedly linked');
    checkStages(result, target, detail);
    assert.equal(result.exitCode, 0, 'positive fixture has nonzero driver status');
    assert(result.stages.every(stage => stage.exitCode === 0), 'positive fixture has a failed stage');
    assert(result.stages.some(stage => ['/ack/lib/ack/em_led', '/ack/lib/ack/em_ass'].includes(stage.program)),
      'positive fixture did not reach an ACK linker');
    assert.equal(result.filename, 'program' + detail.extension, 'wrong linked output filename');
    assert(result.artifact instanceof Uint8Array && result.artifact.byteLength > 0 &&
      result.artifact.byteLength <= detail.maxArtifactBytes, 'missing or oversized linked artifact');
    record.status = 'passed';
  } catch (error) {
    record.failure = observation(error);
  }
  return record;
}

async function main() {
  const report = {schemaVersion: 1, status: 'running',
    scope: 'C default storage sizes, alignments and exact64 admission through the packaged frontend.',
    timeoutMs: TIMEOUT_MS, optimization: [0, 1],
    engine: {name: 'node', version: process.version, platform: process.platform, arch: process.arch},
    startedAt: new Date().toISOString(), cells: []};
  let output, compiler;
  async function checkpoint() {
    if (!output) return;
    await mkdir(dirname(output), {recursive: true});
    const temporary = output + '.tmp-' + process.pid;
    try {
      await writeFile(temporary, JSON.stringify(report, null, 2) + '\n');
      await rename(temporary, output);
    } finally { await rm(temporary, {force: true}); }
  }
  try {
    const args = parseArgs(process.argv.slice(2));
    output = args['--output'] ? resolve(args['--output']) : null;
    if (output) await rm(output, {force: true});
    await checkpoint();
    const packagePath = resolve(args['--package']);
    const baseURL = pathToFileURL(packagePath + sep);
    const manifestBytes = await readFile(new URL('manifest.json', baseURL));
    const manifest = JSON.parse(manifestBytes);
    report.package = {path: packagePath, manifestSha256: sha256(manifestBytes), source: manifest.source ?? null};
    report.harness = {path: 'tests/wasm/data-model-live.mjs', sha256: sha256(await readFile(new URL(import.meta.url)))};
    const {createCompiler, getCompilerCapabilities} = await import(new URL('ack.mjs', baseURL));
    const capabilities = await getCompilerCapabilities({baseURL});
    assert.equal(capabilities.dataModelSchemaVersion, 1, 'package does not advertise declared data models');
    assert.deepEqual(capabilities.targets, manifest.capabilities.targets, 'API/manifest targets differ');
    const targets = args['--targets'] ? args['--targets'].split(',') : capabilities.targets;
    assert(targets.length > 0 && new Set(targets).size === targets.length &&
      targets.every(target => capabilities.targets.includes(target)), 'targets must be distinct advertised IDs');
    report.targets = targets;
    report.advertisedTargets = capabilities.targets;
    for (const target of targets) {
      const detail = capabilities.targetDetails[target];
      assert(detail.languages.includes('c'), target + ': no declared C frontend');
      assert([0, 1].every(level => detail.optimization.includes(level)), target + ': both optimization levels are required');
      assert.deepEqual(detail.dataModel, manifest.capabilities.targetDetails[target].dataModel,
        target + ': API/manifest declared models differ');
    }
    compiler = createCompiler({baseURL, timeoutMs: TIMEOUT_MS});
    await checkpoint();
    for (const target of targets) {
      const detail = capabilities.targetDetails[target];
      for (const optimize of [0, 1]) {
        const cell = {target, optimize, declaredModel: detail.dataModel, status: 'running'};
        report.cells.push(cell);
        cell.positive = await attempt(compiler, target, optimize, detail, fixture(detail.dataModel));
        await checkpoint();
        cell.negative = await attempt(compiler, target, optimize, detail, fixture(detail.dataModel, true),
          /array size is negative/);
        if (detail.dataModel.c.longLong === null) {
          await checkpoint();
          cell.longLongRefusal = await attempt(compiler, target, optimize, detail, WIDE_LITERAL,
            /no long long for this machine/);
        }
        const passed = cell.positive.status === 'passed' && cell.negative.status === 'passed' &&
          (cell.longLongRefusal?.status ?? 'passed') === 'passed';
        cell.status = passed ? 'passed' : 'failed';
        await checkpoint();
        const wide = cell.longLongRefusal ? `; wide literal refusal ${cell.longLongRefusal.status}` : '';
        console.error(`${target} -O${optimize}: layout link ${cell.positive.status}; deliberate frontend refusal ${cell.negative.status}${wide}`);
      }
    }
    assert.equal(sha256(await readFile(new URL('manifest.json', baseURL))), report.package.manifestSha256,
      'package manifest changed during live checks');
    report.summary = {cells: report.cells.length, expectedCells: targets.length * 2,
      linked: report.cells.filter(cell => cell.positive.status === 'passed').length,
      checkedFrontendRefusals: report.cells.filter(cell => cell.negative.status === 'passed').length,
      checkedLongLongRefusals: report.cells.filter(cell => cell.longLongRefusal?.status === 'passed').length,
      failed: report.cells.filter(cell => cell.status !== 'passed').length};
    report.status = report.summary.failed === 0 && report.summary.cells === report.summary.expectedCells ? 'passed' : 'failed';
  } catch (error) {
    report.status = 'failed';
    report.error = observation(error);
  } finally {
    compiler?.dispose();
    report.finishedAt = new Date().toISOString();
    await checkpoint();
  }
  if (output) console.log(`Declared data model live gate: ${report.status}; ${report.cells.length} cells; ${output}`);
  else console.log(JSON.stringify(report, null, 2));
  if (report.status !== 'passed') process.exitCode = 1;
}

if (process.argv.length === 3 && process.argv[2] === '--help') console.log(USAGE);
else await main();
