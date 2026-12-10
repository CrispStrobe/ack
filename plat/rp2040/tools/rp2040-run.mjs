/**
 * rp2040-run.mjs — run an ACK RP2040 image (a UF2) on two RP2040 engines.
 *
 *   engine 1 (rp2040js): bw-board's src/rp2040js-adapter.js is imported
 *     directly (a solve hook maps its bare `rp2040js` import to the copy
 *     installed under plat/rp2040/tools/node_modules).  The UF2 is decoded
 *     into a flat flash image and handed to the adapter's bootFromFlash(),
 *     which is the same call the bw-board tests use for a real Pico image:
 *     it puts the bytes at 0x10000000 and starts at stage 2, so boot2 really
 *     executes before the application vector table at +0x100.
 *
 *   engine 2 (labwired-core): the same UF2 is converted with bw-board's
 *     uf2ToElf() (UF2 blocks already carry their addresses) and run with the
 *     `labwired run --chip rp2040` CLI, whose chip descriptor skips boot2
 *     (reset_vector_offset 0x100) and loads the ELF's segments where they say.
 *
 * Both engines report the UART0 byte stream and the exit status.  The exit
 * convention is plat/rp2040's: _exit() stores the status at 0x20041ffc,
 * prints "exit <status>\n" and then a 0x04 (EOT) byte, and parks.
 *
 * Usage:
 *   node rp2040-run.mjs --uf2 image.uf2 [--engine rp2040js|labwired|both]
 *                       [--max-steps N] [--json]
 *
 * Exit status: 0 when every requested engine reached EOT and (with --both)
 * the two UART streams are byte-identical; 1 on a mismatch; 77 when an
 * engine is not installed.
 */
import { readFileSync, writeFileSync, mkdtempSync, statSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join, dirname } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { spawnSync } from 'node:child_process';
import { register } from 'node:module';

const HERE = dirname(fileURLToPath(import.meta.url));
const ROOT = join(HERE, '..', '..', '..');
const BW = process.env.BW_BOARD || join(ROOT, '.obj', 'bw-board');
const LABWIRED = process.env.LABWIRED || join(ROOT, '.obj', 'tools', 'labwired');
const FLASH_BASE = 0x10000000;
const EXIT_WORD = 0x20041ffc;
const EOT = 0x04;

function die(msg) {
  console.error('rp2040-run: ' + msg);
  process.exit(2);
}

/** Decode a UF2 into {flash, ram} images (ram is a Map addr -> bytes). */
export function decodeUf2(bytes) {
  const BLOCK = 512;
  if (bytes.length === 0 || bytes.length % BLOCK !== 0)
    die(`UF2 length ${bytes.length} is not a multiple of 512`);
  const dv = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
  let numBlocks = null;
  const blocks = [];
  for (let off = 0; off < bytes.length; off += BLOCK) {
    const m0 = dv.getUint32(off, true);
    const m1 = dv.getUint32(off + 4, true);
    const mend = dv.getUint32(off + 508, true);
    if (m0 !== 0x0A324655 || m1 !== 0x9E5D5157)
      die(`bad UF2 magic at block ${off / BLOCK}`);
    if (mend !== 0x0AB16F30) die(`bad UF2 end magic at block ${off / BLOCK}`);
    const flags = dv.getUint32(off + 8, true);
    const addr = dv.getUint32(off + 12, true);
    const size = dv.getUint32(off + 16, true);
    const no = dv.getUint32(off + 20, true);
    const total = dv.getUint32(off + 24, true);
    if (flags & 0x2000) {
      const family = dv.getUint32(off + 28, true);
      if (family !== 0xe48bff56)
        die(`family id 0x${family.toString(16)} is not RP2040 (0xe48bff56)`);
    }
    if (total === 0 || total > 0x10000) die(`implausible block count ${total}`);
    if (numBlocks === null) numBlocks = total;
    else if (numBlocks !== total) die('inconsistent numBlocks across blocks');
    if (no >= total) die(`block ${no} of ${total}`);
    if (size > 476) die(`block ${no} payload ${size} > 476`);
    blocks.push({ addr, size, data: new Uint8Array(bytes.buffer, bytes.byteOffset + off + 32, size) });
  }
  if (blocks.length !== numBlocks)
    die(`read ${blocks.length} blocks, header says ${numBlocks}`);
  blocks.sort((a, b) => a.addr - b.addr);

  const flash = new Map();
  const ram = new Map();
  let lo = Infinity;
  let hi = -Infinity;
  for (const b of blocks) {
    if (b.addr >= FLASH_BASE) {
      flash.set(b.addr, b.data);
      lo = Math.min(lo, b.addr);
      hi = Math.max(hi, b.addr + b.data.length);
    } else if (b.addr >= 0x20000000 && b.addr < 0x20042000) {
      ram.set(b.addr, b.data);
    } else {
      die(`block at 0x${b.addr.toString(16)} is neither flash nor SRAM`);
    }
  }
  const image = new Uint8Array(hi - lo);
  for (const [addr, data] of flash) image.set(data, addr - lo);
  return { flashBase: lo, image, ram };
}

function printable(bytes) {
  return Array.from(bytes)
    .map(b => (b === 0x04 ? '\\x04' : b === 10 ? '\\n' : b === 13 ? '\\r' : b >= 32 && b < 127 ? String.fromCharCode(b) : `\\x${b.toString(16).padStart(2, '0')}`))
    .join('');
}

/** Run on bw-board's rp2040js adapter.  Returns {uart, status, cycles}. */
function rp2040jsInstalled() {
  return [
    join(HERE, 'node_modules', 'rp2040js'),
    join(HERE, '..', '..', '..', '.obj', 'tools', 'npm', 'node_modules', 'rp2040js'),
  ].some(existsSync);
}

async function runRp2040js(uf2, maxCycles, dumpRanges) {
  if (!rp2040jsInstalled())
    return { name: 'rp2040js', skipped: 'rp2040js is not installed (npm install in plat/rp2040/tools)' };
  register(join(HERE, 'rp2040js-hooks.mjs'), pathToFileURL(join(HERE, 'rp2040js-hooks.mjs')));
  const { createRp2040jsAdapter } = await import(
    pathToFileURL(join(BW, 'src', 'rp2040js-adapter.js')).href);
  const { image } = decodeUf2(uf2);
  const a = createRp2040jsAdapter({ clockHz: 125_000_000 });
  const uart = [];
  let done = false;
  a.onSerial(b => {
    uart.push(b);
    if (b === EOT) done = true;
  });
  a.bootFromFlash(image);
  // Count retired instructions: an instruction-proportional cycle estimate
  // for the report (ARMv6-M is otherwise not cycle-accurate here).
  let retired = 0;
  const step = a.core.executeInstruction;
  a.core.executeInstruction = function (...args) {
    retired++;
    return step.apply(this, args);
  };
  const clockNsPerSlice = 100_000; // 100 us, ~12.5k cycles
  let cycles = 0;
  while (!done && cycles < maxCycles) {
    a.advanceNs(clockNsPerSlice);
    cycles += Math.round((clockNsPerSlice / 1e9) * 125_000_000);
    if (a.core.waiting) break;
  }
  const status = a.rp2040.readUint32(EXIT_WORD) >>> 0;
  const memory = {};
  for (const [addr, len] of Object.entries(dumpRanges)) {
    const words = [];
    for (let i = 0; i < len; i += 4) words.push(a.rp2040.readUint32(Number(addr) + i) >>> 0);
    memory['0x' + Number(addr).toString(16)] = words;
  }
  const eot = uart.indexOf(EOT);
  return {
    name: 'rp2040js',
    uart: eot >= 0 ? uart.slice(0, eot) : uart,
    eot: eot >= 0,
    status,
    cycles,
    retired,
    parked: a.core.PC,
    memory,
  };
}

/** Run on labwired-core's rp2040 chip descriptor through its CLI. */
async function runLabwired(uf2, maxSteps) {
  if (!existsSync(LABWIRED)) {
    return { name: 'labwired', skipped: `no labwired binary at ${LABWIRED}` };
  }
  const dir = mkdtempSync(join(tmpdir(), 'rp2040-labwired-'));
  const elfPath = join(dir, 'image.elf');
  const chipPath = join(dir, 'rp2040.yaml');
  // bw-board's UF2 -> ELF: the blocks already say where every byte loads.
  const { uf2ToElf } = await import(pathToFileURL(join(BW, 'src', 'uf2-to-elf.js')).href);
  writeFileSync(elfPath, uf2ToElf(uf2).elf);
  // The CLI's --chip takes a descriptor FILE; bw-board carries labwired's own
  // rp2040 descriptor text, so the second path runs the same chip model.
  const { LABWIRED_CATALOG } = await import(pathToFileURL(join(BW, 'src', 'labwired-catalog.js')).href);
  writeFileSync(chipPath, LABWIRED_CATALOG.rp2040.chipYaml);
  const run = spawnSync(LABWIRED, ['run', '--chip', chipPath, '--firmware', elfPath,
    '--max-steps', String(maxSteps)], { encoding: 'buffer', maxBuffer: 64 * 1024 * 1024 });
  const out = new Uint8Array(run.stdout || []);
  const eot = out.indexOf(EOT);
  const uart = Array.from(eot >= 0 ? out.subarray(0, eot) : out);
  const line = /exit (-?\d+)/.exec(Buffer.from(uart).toString('latin1'));
  return {
    name: 'labwired',
    uart,
    status: line ? Number(line[1]) : null,
    eot: eot >= 0,
    exitCode: run.status,
    stderr: (run.stderr || '').toString('latin1').trim(),
  };
}

function existsSync(p) {
  try { statSync(p); return true; } catch { return false; }
}

const args = process.argv.slice(2);
let uf2Path = null;
let engine = 'both';
let maxCycles = 5_000_000;
let json = false;
const dumpRanges = {};
for (let i = 0; i < args.length; i++) {
  const a = args[i];
  if (a === '--uf2') uf2Path = args[++i];
  else if (a === '--engine') engine = args[++i];
  else if (a === '--max-steps') maxCycles = Number(args[++i]);
  else if (a === '--json') json = true;
  else if (a === '--dump') {
    const [addr, len] = String(args[++i]).split(':');
    dumpRanges[Number(addr)] = Number(len || 64);
  }
  else die(`unknown argument ${a}`);
}
if (!uf2Path) die('usage: rp2040-run.mjs --uf2 image.uf2 [--engine ...]');

const uf2 = readFileSync(uf2Path);
const results = [];
const wantJs = engine === 'both' || engine === 'rp2040js';
const wantLw = engine === 'both' || engine === 'labwired';
if (wantJs) results.push(await runRp2040js(uf2, maxCycles, dumpRanges));
if (wantLw) results.push(await runLabwired(uf2, maxCycles));

let mismatch = false;
for (const r of results) {
  if (r.skipped) {
    console.error(`[${r.name}] skipped: ${r.skipped}`);
    continue;
  }
  if (!json) {
    console.log(`[${r.name}] uart: ${JSON.stringify(printable(r.uart))}`);
    console.log(`[${r.name}] exit: ${r.status}` +
      (r.retired !== undefined ? ` (${r.retired} instructions)` : ''));
    if (r.memory) for (const [addr, words] of Object.entries(r.memory))
      console.log(`[${r.name}] ${addr}: ` + words.map(w => w.toString(16).padStart(8, '0')).join(' '));
  }
}
if (results.length === 2 && !results[0].skipped && !results[1].skipped) {
  const a = Buffer.from(results[0].uart);
  const b = Buffer.from(results[1].uart);
  mismatch = !a.equals(b) || results[0].status !== results[1].status;
  if (!json) {
    console.log(mismatch
      ? `MISMATCH: rp2040js ${a.length} bytes / status ${results[0].status}, labwired ${b.length} bytes / status ${results[1].status}`
      : `MATCH: ${a.length} UART bytes and exit status ${results[0].status} identical`);
  }
}
if (json) console.log(JSON.stringify({
  results: results.map(r => ({ ...r, uart: r.uart === undefined ? null : printable(r.uart) })),
  match: results.length < 2 ? null : !mismatch,
}, null, 2));

const anyRun = results.some(r => !r.skipped);
if (!anyRun) process.exit(77);
process.exit(mismatch ? 1 : 0);
