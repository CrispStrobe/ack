/* Exercise cpp.ansi through the distributed compiler and its worker. */
import assert from 'node:assert/strict';
import {readFile, writeFile} from 'node:fs/promises';
import {resolve, sep} from 'node:path';
import {pathToFileURL} from 'node:url';

const [directory, output] = process.argv.slice(2);
assert.ok(directory && output, 'Usage: node tests/wasm/cpp-warning.mjs PACKAGE REPORT.json');
const baseURL = pathToFileURL(resolve(directory) + sep);
const {createCompiler} = await import(new URL('ack.mjs', baseURL));
const {source} = JSON.parse(await readFile(new URL('manifest.json', baseURL)));
const compiler = createCompiler({baseURL, timeoutMs: 60000});
const report = {source, target: 'em44', engine: process.version, cases: []};
const active = '#warning board default chosen\n';
const warning = '"probe.c", line 1: (warning) board default chosen';
const error = 'user error:  board missing';
try {
    for (const [name, prefix, status, diagnostics] of [
        ['plain', '', 0, []],
        ['active', active, 0, [warning]],
        ['inactive', '#if 0\n' + active + '#endif\n', 0, []],
        ['nested', '#if 1\n#else\n#if 1\n' + active + '#endif\n#endif\n', 0, []],
        ['header', '#include "board.h"\n', 0, ['"./board.h", line 2: (warning) from header']],
        ['error', '#error board missing\n', 1, ['"probe.c", line 1: ' + error]],
        ['following', active + '#error board missing\n', 1, [warning, '"probe.c", line 2: ' + error]],
        ['unknown', '#warnign typo\n', 1, ['"probe.c", line 1: warnign: unknown control']],
    ]) {
        const files = {'probe.c': prefix + 'int main(void) { return 42; }\n',
            'board.h': '\n#warning from header\n'};
        const result = await compiler.compile({target: report.target, language: 'c', optimize: 0,
            entrypoints: ['probe.c'], files, output: 'program.out'}).catch(failure => {
            assert.equal(failure.code, 'COMPILE_FAILED', name);
            assert.equal(failure.artifact, undefined, name);
            return failure;
        });
        assert.equal(result.exitCode, status, name + ' ' + result.diagnostics);
        assert.ok(result.stages.some(stage => stage.program === '/ack/lib/ack/cpp.ansi'
            && stage.exitCode === status), name);
        if (!status) assert.ok(result.artifact?.length > 0, name);
        // Keep any driver failure notice separate from cpp.ansi diagnostics.
        const lines = result.stderr.split(/\r?\n/).filter(line => line && line !== 'Pre-processor failed');
        assert.deepEqual(lines, diagnostics, name);
        report.cases.push({name, exitCode: result.exitCode, diagnostics: lines,
            bytes: result.artifact?.length ?? 0});
    }
    await writeFile(output, JSON.stringify(report, null, 2) + '\n');
    console.log('EM44 C preprocessor passed', report.cases.length, 'cases on Wasm', source.revision);
} finally {
    compiler.dispose();
}
