#!/usr/bin/env node
// Replay the MINIX stage choice with two extracted, pinned ACK distributions.
// Node supplies the WebAssembly engine. The two compiler packages supply
// the real driver and stages. em_decode is a deliberate observation point.
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { readFile } from 'node:fs/promises';
import { resolve } from 'node:path';
import { pathToFileURL } from 'node:url';

const root = new URL('../../../../', import.meta.url);
const record = JSON.parse(await readFile(new URL('wasm-driver-probe.json', import.meta.url)));
const [oldDir, newDir] = process.argv.slice(2);
if (!oldDir || !newDir) throw Error('Pass the extracted general and reduced package directories');
const sha256 = bytes => createHash('sha256').update(bytes).digest('hex');
const virtualFiles = JSON.parse(await readFile(resolve(oldDir, 'filesystem.json'))).files;
const descriptor = await readFile(new URL('plat/minix68k/descr', root));
const platformHeader = await readFile(new URL('plat/minix68k/include/ack/plat.h', root));

async function executable(dir, name, expectedHash) {
  const wasm = await readFile(resolve(dir, name + '.wasm'));
  assert.equal(sha256(wasm), expectedHash, name);
  const { default: factory } = await import(pathToFileURL(resolve(dir, name + '.mjs')));
  return { factory, wasm };
}

function instantiate({ factory, wasm }, options) {
  let ready = false;
  const module = { ...options, wasmBinary: wasm, noInitialRun: true,
    onRuntimeInitialized() { ready = true; } };
  const promise = factory(module);
  if (!ready) {
    promise.catch(() => {});
    throw Error('The pinned compiler stage did not initialize synchronously');
  }
  return module;
}

function run(module, args) {
  try { return module.callMain(args) ?? 0; }
  catch (error) {
    if (error.name === 'ExitStatus') return error.status;
    throw error;
  }
}

function write(fs, path, bytes) {
  fs.mkdirTree(path.slice(0, path.lastIndexOf('/')));
  fs.writeFile(path, bytes);
}

function probe(driverBinary, children, source, level, suffix) {
  const stages = [], bytes = new Uint8Array(1), stdout = [], stderr = [];
  let driver, decoderInput;
  function stage(program, argv) {
    const parent = driver.FS;
    if (program === '/ack/lib/ack/em_decode') {
      decoderInput = parent.readFile(argv[1]);
      stages.push({ name: argv[0], code: 127 });
      return 127 << 8;
    }
    const executable = children.get(program);
    assert.ok(executable, program);
    const forward = fd => byte => {
      if (byte == null) return;
      bytes[0] = byte;
      parent.write(parent.getStream(fd), bytes, 0, 1);
    };
    const child = instantiate(executable, {
      thisProgram: argv[0],
      stdin: () => parent.read(parent.getStream(0), bytes, 0, 1) ? bytes[0] : null,
      stdout: forward(1), stderr: forward(2),
      preRun: [m => {
        m.PROXYFS.stream_ops.dup = stream => {
          stream.nfd = stream.node.mount.opts.fs.dupStream(stream.nfd);
        };
        for (const path of ['/ack', '/work', '/tmp']) {
          m.FS.mkdirTree(path);
          m.FS.mount(m.PROXYFS, { root: path, fs: parent }, path);
        }
        m.FS.chdir(parent.cwd());
        m.ENV.ACKDIR = '/ack';
        m.ENV.TMPDIR = '/tmp';
      }],
    });
    const code = run(child, argv.slice(1));
    stages.push({ name: argv[0], code });
    return code << 8;
  }
  driver = instantiate(driverBinary, { thisProgram: 'ack', ackRunStage: stage,
    stdin: () => null, stdout: b => { if (b != null) stdout.push(b); },
    stderr: b => { if (b != null) stderr.push(b); },
    preRun: [m => {
      for (const item of virtualFiles) {
        if (item.path.includes('/include/') || item.path === '/ack/share/ack/descr/fe') {
          write(m.FS, item.path, Buffer.from(item.data, 'base64'));
        }
      }
      write(m.FS, '/ack/share/ack/descr/minix68k', descriptor);
      write(m.FS, '/ack/share/ack/minix68k/include/ack/plat.h', platformHeader);
      write(m.FS, '/work/main.c', Buffer.from(source));
      m.FS.chdir('/work');
      m.ENV.ACKDIR = '/ack';
      m.ENV.TMPDIR = '/tmp';
    }],
  });
  const output = 'optimization.' + suffix;
  const code = run(driver, ['-v', '-mminix68k', '-O' + level, '-c.' + suffix, '-o', output, 'main.c']);
  const data = suffix === 'e' ? decoderInput : driver.FS.readFile('/work/' + output);
  assert.equal(code, suffix === 'e' ? 1 : 0);
  assert.ok(data?.length);
  return { stages, digest: sha256(data), bytes: data.length,
    trace: Buffer.concat([Buffer.from(stdout), Buffer.from(stderr)]).toString() };
}

const [before, after] = record.packages;
const oldDriver = await executable(oldDir, 'ack-driver', before.wasm['ack-driver']);
const newDriver = await executable(newDir, 'ack-driver', after.wasm['ack-driver']);
const children = new Map();
for (const [path, name] of [['cpp.ansi', 'stage-cpp'], ['em_cemcom.ansi', 'stage-cem'], ['em_opt', 'stage-opt']]) {
  children.set('/ack/lib/ack/' + path, await executable(oldDir, name, before.wasm[name]));
}
for (const fixture of ['hello', 'integers']) {
  let source = await readFile(new URL('tests/wasm/' + fixture + '.c', root), 'utf8');
  if (fixture === 'integers') {
    const original = 'name, sum, product, wrap + 1U);';
    assert.equal(source.split(original).length, 2);
    source = source.replace(original, 'name, sum, product, (unsigned int)(unsigned short)(wrap + 1U));');
  }
  for (const [label, driver] of [['oldzip', oldDriver], ['newzip', newDriver]]) {
    for (const level of [0, 1]) {
      for (const suffix of ['e', level ? 'm' : 'k']) {
        const actual = probe(driver, children, source, level, suffix);
        const expected = record.runs.find(x => x.label === label + '/' + fixture && x.level === level && x.stopSuffix === suffix);
        const artifact = expected.output ?? expected.stages.at(-1).compactInput;
        assert.equal(actual.digest, artifact.sha256);
        assert.equal(actual.bytes, artifact.bytes);
        assert.deepEqual(actual.stages, expected.stages.map(s => ({ name: s.args[0], code: s.exitCode })));
        const phaseNames = text => text.trim().split(/\r?\n/).map(line => line.split(/\s+/)[0]);
        assert.deepEqual(phaseNames(actual.trace), phaseNames(expected.stdout + expected.stderr));
        console.log(label, fixture, '-O' + level, '-c.' + suffix, actual.bytes, actual.digest);
      }
    }
  }
}
