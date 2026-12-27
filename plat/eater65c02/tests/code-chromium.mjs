// Run the unbundled Code modules, compiler worker and GPASCAL machine on loopback.
import assert from 'node:assert/strict';
import {once} from 'node:events';
import {createReadStream} from 'node:fs';
import {createServer} from 'node:http';
import {extname, resolve} from 'node:path';
import {pathToFileURL} from 'node:url';

const mime = {'.js': 'text/javascript', '.mjs': 'text/javascript',
    '.json': 'application/json', '.wasm': 'application/wasm'};

function serve(checkout, bundle, board) {
    const gui = resolve(checkout, 'overlay/scratch-gui');
    const mounts = [
        ['/static/ack-wasm-cpm/', bundle],
        ['/static/ack-em22/', resolve(gui, 'static/ack-em22')],
        ['/static/ack-emvm/', resolve(gui, 'static/ack-emvm')],
        ['/src/lib/', resolve(gui, 'src/lib')],
        ['/board/', resolve(board, 'src')],
    ];
    return createServer((request, response) => {
        if (request.url === '/') {
            response.writeHead(200, {'Content-Type': 'text/html'});
            return response.end('<!doctype html><title>ACK Eater test</title>');
        }
        const path = new URL(request.url, 'http://localhost').pathname;
        const mount = mounts.find(([prefix]) => path.startsWith(prefix));
        const type = mime[extname(path)];
        if (!mount || !type || !/^\/[a-zA-Z0-9_./-]+$/.test(path)) {
            return response.writeHead(404).end();
        }
        const relative = path.slice(mount[0].length);
        if (relative.startsWith('/')) return response.writeHead(404).end();
        response.setHeader('Content-Type', type);
        createReadStream(resolve(mount[1], relative))
            .on('error', () => response.writeHead(404).end()).pipe(response);
    });
}

async function runCases({cases, manifestSha256}) {
    const {ackRouteFor, compileAck, ackMachineConfig} = await import('/src/lib/bw-lang/ack.js');
    const {runMachineConfig} = await import('/src/lib/bw-machines/run-machine.js');
    const {M6502Machine, GPASCAL} = await import('/board/m6502-machine.js');
    const hex = data => Array.from(data, b => b.toString(16).padStart(2, '0')).join('');
    const sha = async data => hex(new Uint8Array(await crypto.subtle.digest('SHA-256', data)));
    const manifest = await fetch('/static/ack-wasm-cpm/manifest.json');
    if (await sha(await manifest.arrayBuffer()) !== manifestSha256) throw Error('Wrong browser package');
    const images = {};
    for (const {language, name, source} of cases) {
        const route = ackRouteFor(language, 'eater6502', 'eater65c02');
        const rom = await compileAck(source, route, {
            fetcher: () => { throw Error('Remote compiler requested'); },
        });
        const {detail} = await runMachineConfig(ackMachineConfig(route), {
            fetcher: () => ({bytes: rom}), dispatch: () => {},
        });
        if (detail.kind !== 'eater6502' || detail.slotId !== 'rom' ||
                detail.machinePreset !== 'ack-eater65c02' || await sha(detail.bytes) !== await sha(rom)) {
            throw Error(name + ': incorrect machine handoff');
        }
        const serial = [];
        const machine = new M6502Machine(GPASCAL, {onSerial: byte => serial.push(byte)});
        machine.loadRom(detail.bytes, 0x8000);
        machine.mem.fill(0xa5, 0, 0x4000);
        machine.reset();
        const start = machine.cycles;
        while (serial.at(-1) !== 4 && machine.cycles - start < 1_000_000) {
            if (!machine.step()) break;
        }
        if (serial.at(-1) !== 4) throw Error(name + ': missing serial EOT');
        images[name] = {romSha256: await sha(rom), serialHex: hex(serial),
            ramSha256: await sha(machine.mem.subarray(0, 0x4000)), cycles: machine.cycles - start};
    }
    return images;
}

export async function checkChromium(checkout, bundle, board, cases, manifestSha256) {
    const {chromium} = await import(pathToFileURL(resolve(checkout, 'node_modules/playwright/index.mjs')));
    const server = serve(checkout, bundle, board);
    server.listen(0, '127.0.0.1');
    await once(server, 'listening');
    let browser;
    try {
        const origin = 'http://127.0.0.1:' + server.address().port;
        browser = await chromium.launch({executablePath: process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH});
        const context = await browser.newContext({serviceWorkers: 'block'});
        const blocked = [];
        await context.route('**/*', route => {
            if (new URL(route.request().url()).origin === origin) return route.continue();
            blocked.push(route.request().url());
            return route.abort();
        });
        const page = await context.newPage();
        page.on('response', r => { if (!r.ok()) console.error(r.status(), r.url()); });
        await page.goto(origin);
        const images = await page.evaluate(runCases, {cases, manifestSha256});
        assert.deepEqual(blocked, [], 'unexpected external requests');
        return {version: browser.version(), images};
    } finally {
        await browser?.close();
        server.close();
    }
}
