// Run the same DOS child bytes on an x87 machine and a guarded 386.
import assert from 'node:assert/strict';
import {execFileSync, spawnSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {mkdirSync, readFileSync, writeFileSync} from 'node:fs';
import {join, resolve} from 'node:path';
import {pathToFileURL} from 'node:url';

const [guests, media, app, board, output] = process.argv.slice(2).map(p => resolve(p));
assert(output, 'usage: node run.mjs GUESTS MEDIA APP_CHECKOUT BOARD OUTPUT');
const hash = data => createHash('sha256').update(data).digest('hex');
const read = (root, path) => readFileSync(join(root, path));
const gui = join(app, 'overlay/scratch-gui');
const fat = join(gui, 'src/lib/bw-machines/kim1-xkim-fat.js');
const {readDosFloppyFiles, writeDosFloppyFiles} = await import(pathToFileURL(fat));
const {createDebugTarget, applyMedia} = await import(pathToFileURL(join(board, 'src/index.js')));
const base = read(media, 'freedos-1200.img');
const extender = execFileSync('unzip', ['-p', join(media, 'cwsdpmi.zip'), 'BIN/CWSDPMI.EXE']);
assert.equal(hash(base), '5feef85e05b161d242f9e816b86d72e16ed24ffe90d5c19cbfc215beb109e7d9');
assert.equal(hash(extender), '2de899fecaa90632b8b9bdfc0305cb0375e59ae252c37e32d06c1ed3f98a8f44');
const bios = read(gui, 'static/roms/free-386-bochs-bios.rom');
const vga = read(gui, 'static/roms/free-386-vgabios-lgpl.bin');
const runner = read(guests, 'RUNNER.COM');
const probe = read(guests, 'DPMIPRB.COM');
const qemu = process.env.QEMU_I386 || 'qemu-system-i386';
const report = {
    qemu: execFileSync(qemu, ['--version'], {encoding: 'utf8'}).split('\n')[0],
    inputs: {floppy: hash(base), extender: hash(extender), bios: hash(bios), vga: hash(vga),
        runner: hash(runner), probe: hash(probe), fat: hash(readFileSync(fat)),
        cpu: hash(read(board, 'src/experimental/i80386.js'))},
    cases: []
};
mkdirSync(output);

function floppy(image, mode) {
    const text = lines => Buffer.from(lines.join('\r\n') + '\r\n', 'ascii');
    const config = ['DOS=LOW', 'BUFFERS=20', 'FILES=40',
        'SHELL=\\FREEDOS\\BIN\\COMMAND.COM \\FREEDOS\\BIN /E:2048 /P=\\FDAUTO.BAT'];
    const startup = ['@ECHO OFF'];
    if (mode === 'normal') startup.push('CWSDPMI -p -s- > DPMIOUT.TXT', 'IF ERRORLEVEL 1 GOTO FAIL');
    if (mode !== 'loader') startup.push('DPMIPRB.COM', 'IF ERRORLEVEL 1 GOTO FAIL', 'ECHO READY>DPMIOK.TXT');
    startup.push('RUNNER.COM', 'IF ERRORLEVEL 1 GOTO FAIL', 'GOTO DONE',
        ':FAIL', 'ECHO FAILED>FAIL.TXT', ':DONE', 'EXITVM.COM');
    // MOV AL,42 / OUT 0xf4,AL / INT 20h. QEMU exits with (42 << 1) | 1
    // after DOS closes the status file. On the board, return to COMMAND.COM.
    const files = {'FDCONFIG.SYS': text(config), 'FDAUTO.BAT': text(startup),
        'EXITVM.COM': Buffer.from([0xb0, 42, 0xe6, 0xf4, 0xcd, 0x20]),
        'CWSDPMI.EXE': extender, 'DPMIPRB.COM': probe, 'RUNNER.COM': runner, 'TEST.EXE': image};
    const disk = writeDosFloppyFiles(new Uint8Array(base),
        Object.entries(files).map(([name, bytes]) => ({name, bytes})));
    assert.deepEqual(outputs(disk), {});
    return disk;
}

function outputs(disk) {
    const names = ['RESULT.BIN', 'STDOUT.TXT', 'STDERR.TXT', 'DPMI.BIN', 'DPMIOK.TXT', 'FAIL.TXT'];
    const files = readDosFloppyFiles(disk).filter(f => names.includes(f.name.toUpperCase()));
    return Object.fromEntries(files.map(f => [f.name.toUpperCase(), Buffer.from(f.bytes).toString('hex')]));
}

function emulate(disk, name) {
    const file = join(output, name + '.img');
    writeFileSync(file, disk);
    const child = spawnSync(qemu, ['-machine', 'pc,accel=tcg', '-cpu', 'pentium', '-m', '16',
        '-display', 'none', '-serial', 'none', '-monitor', 'none', '-nic', 'none', '-no-reboot',
        '-device', 'isa-debug-exit,iobase=0xf4,iosize=0x04', '-boot', 'a',
        '-drive', 'if=floppy,format=raw,file=' + file], {timeout: 30000, killSignal: 'SIGKILL'});
    if (child.error) throw child.error;
    assert.equal(child.status, 85, String(child.stderr));
    return outputs(readFileSync(file));
}

async function guarded(disk) {
    const {adapter, target} = await createDebugTarget('i80386',
        {profile: 'freedos-vga', rejectUnsupportedX87: true});
    try {
        const {machine} = adapter;
        const applied = applyMedia({kind: 'i80386', adapter, machine},
            {bios, 'vga-rom': vga, floppy: new Uint8Array(disk)});
        assert.deepEqual(applied.errors, []);
        machine.reset();
        for (let batch = 0; batch < 900; batch++) {
            try {
                for (let i = 0; i < 20000; i++) machine.step();
            } catch (error) {
                if (!error.message.includes('This 386 machine has no x87 floating-point coprocessor')) throw error;
                return {guard: error.message, files: outputs(adapter.captureFloppy())};
            }
            const bytes = target.readMem('mem', 0xb8000, 4000);
            const screen = String.fromCharCode(...bytes.filter((_, i) => i % 2 === 0)).trim();
            assert.doesNotMatch(screen, /\bFault\b/i);
            if (screen.endsWith('A:\\>')) {
                try {
                    const files = outputs(adapter.captureFloppy());
                    if (files['RESULT.BIN']) return {guard: null, files};
                } catch (error) {
                    if (!error.message.includes('floppy drive is busy')) throw error;
                }
            }
        }
        throw new Error('board exceeded 18 million steps');
    } finally {
        target.detach?.();
        adapter.destroy?.();
    }
}

const hex = s => Buffer.from(s.replaceAll('\n', '\r\n'), 'ascii').toString('hex');
const ready = {'DPMI.BIN': '00000100', 'DPMIOK.TXT': hex('READY\n')};
const algol = s => 'STARTING ...\n' + s + '\n\n ... AND YET ANOTHER ALGOL68 PROGRAM RUNS TO COMPLETION\n';
const cases = [
    ['zero', 'OK \n'], ['one', 'OK \n', 1],
    ...[0, 1].flatMap(opt => [
        ['area' + opt, algol('42'), 0, true],
        ['algol' + opt, algol('Algol 68 runtime: 18 checks, 0 failures'), 0, true],
        ['basic' + opt, 'ACK floating FOR ok\n', 0, true]
    ]),
    ['loader', 'No DPMI host installed', 255], ['probe', '']
];
for (const [name, stdout, code = 0, needsX87 = false] of cases) {
    const mode = ['loader', 'probe'].includes(name) ? name : 'normal';
    const image = read(guests, (mode === 'normal' ? name : 'zero') + '.exe');
    const disk = floppy(image, mode);
    const row = {name, image: hash(image), disk: hash(disk)};
    report.cases.push(row);
    try {
        row.qemu = emulate(disk, name);
        if (mode === 'probe') {
            assert.equal(row.qemu['FAIL.TXT'], hex('FAILED\n'));
            assert.match(row.qemu['DPMI.BIN'], /^[0-9a-f]{8}$/);
            assert.notEqual(row.qemu['DPMI.BIN'].slice(0, 4), '0000');
            assert.deepEqual(Object.keys(row.qemu).sort(), ['DPMI.BIN', 'FAIL.TXT']);
        } else {
            assert.deepEqual(row.qemu, {...(mode === 'normal' ? ready : {}),
                'RESULT.BIN': Buffer.from([code, 0]).toString('hex'),
                'STDOUT.TXT': hex(stdout), 'STDERR.TXT': ''});
        }
        if (mode === 'normal') {
            row.board = await guarded(disk);
            assert.equal(Boolean(row.board.guard), needsX87);
            if (needsX87) {
                for (const [key, value] of Object.entries(ready)) assert.equal(row.board.files[key], value);
                assert(!('RESULT.BIN' in row.board.files) && !('FAIL.TXT' in row.board.files));
            } else assert.deepEqual(row.board.files, row.qemu);
        }
        row.passed = true;
        console.log('passed', name);
    } finally {
        writeFileSync(join(output, 'report.json'), JSON.stringify(report, null, 2) + '\n');
    }
}
