#!/usr/bin/env node
import { createHash } from "node:crypto";
import { readFile } from "node:fs/promises";

if (process.argv.length !== 3) throw Error("Usage: node replay.mjs /path/to/cpu8051.js");
const source = await readFile(process.argv[2]);
const blob = createHash("sha1").update(`blob ${source.length}\0`).update(source).digest("hex");
if (blob !== "36a75adee2e14ab929c041ce0db022f4d187fe6e") throw Error("Unexpected CPU source");
const { CPU8051 } = await import("data:text/javascript;base64," + source.toString("base64"));

// These hand-encoded instruction streams isolate the signed comparison emitted
// by ra_cmp_c and the two placements considered by rotate_loop. Each stream
// starts by setting B=0 and conditionally branching into the loop body.
const layouts = [
    {
        name: "top-tested",
        hex: "75f000e5457015e5416480f5f0c3e5429540e543648095f0500c05440542e5427002054380e1",
        test: 7,
        expected: [3, 2, 3, 2, 0, 0, 1]
    },
    {
        name: "rotated-with-hoist",
        hex: "75f000e545700ae5416480f5f0800a05440542e54270020543c3e5429540e543648095f040e9",
        test: 25,
        expected: [3, 0, 3, 0, 0, 0, 3]
    },
    {
        name: "rotated-with-complete-test",
        hex: "75f000e5457004800a05440542e54270020543e5416480f5f0c3e5429540e543648095f040e3",
        test: 19,
        expected: [3, 2, 3, 2, 0, 0, 1]
    }
];

// The last case models an independent writer changing only the high byte
// of the bound after the first iteration, turning +3 into -253.
const cases = [
    [0, 3, false, false], [0, 3, true, false],
    [-258, -255, false, false], [-258, -255, true, false],
    [3, 3, false, false], [3, 3, true, false],
    [0, 3, false, true]
];
const rows = [];
for (const layout of layouts) {
    const bytes = Uint8Array.from(layout.hex.match(/../g), byte => parseInt(byte, 16));
    for (const [index, [first, limit, enterBody, changeBound]] of cases.entries()) {
        const code = new Uint8Array(65536);
        code.set(bytes);
        const cpu = new CPU8051({ code });
        // Little-endian bound and index, body count, branch-into-body flag.
        cpu.data.set([limit & 255, (limit >> 8) & 255, first & 255,
            (first >> 8) & 255, 0, Number(enterBody)], 0x40);
        let steps = 0;
        let changed = false;
        while (cpu.pc !== bytes.length && steps < 6000) {
            if (changeBound && !changed && cpu.pc === layout.test && cpu.data[0x44] === 1) {
                cpu.data[0x41] = 0xff;
                changed = true;
            }
            cpu.step();
            steps++;
        }
        const hits = cpu.data[0x44];
        if (cpu.pc !== bytes.length || hits !== layout.expected[index] || changed !== changeBound) {
            throw Error(`Unexpected result for ${layout.name}, case ${index + 1}, hits ${hits}, PC ${cpu.pc}`);
        }
        rows.push({ layout: layout.name, first, limit, enterBody, changeBound, hits, steps });
    }
}

console.log(JSON.stringify(rows, null, 2));
