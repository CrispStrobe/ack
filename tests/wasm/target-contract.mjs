/* A real compiler worker for each advertised target/language/optimization cell.
 * Target execution is measured separately by the Python native oracle.
 */
const FRONTENDS = {c: 'em_cemcom.ansi', pascal: 'em_pc', modula2: 'em_m2', basic: 'em_bem', fortran: 'f2c', occam: 'em_occam', algol68: 'em_a68s44'};
function check(condition, message) {
    if (!condition) throw new Error(message);
}
function canonical(value) {
    if (Array.isArray(value)) return value.map(canonical);
    if (value && typeof value === 'object') return Object.fromEntries(
        Object.keys(value).sort().map(key => [key, canonical(value[key])]));
    return value;
}
function bytes64(bytes) {
    let value = '';
    for (const byte of bytes) value += String.fromCharCode(byte);
    return btoa(value);
}
function failureRecord(error) {
    return {name: error.name, code: error.code, message: error.message,
        diagnostics: error.diagnostics, stages: error.stages};
}
export async function qualifyTargets(createCompiler, getCompilerCapabilities, input, baseURL,
    checkpoint = async () => {}) {
    const capabilities = await getCompilerCapabilities({baseURL});
    check(JSON.stringify(capabilities.targets) === JSON.stringify(input.capabilities.targets),
        'public target capabilities differ from the build manifest');
    check(capabilities.dataModelSchemaVersion === input.capabilities.dataModelSchemaVersion,
        'public data model schema differs from the build manifest');
    for (const target of input.targets) {
        const actual = capabilities.targetDetails[target];
        const expected = input.capabilities.targetDetails[target];
        check(actual && expected, 'missing capabilities for ' + target);
        for (const field of ['languages', 'extension', 'optimization', 'maxArtifactBytes', 'runner', 'algolRuntimeProfile']) {
            check(JSON.stringify(actual[field]) === JSON.stringify(expected[field]),
                target + ': public ' + field + ' differs from the build manifest');
        }
        check(JSON.stringify(canonical(actual.dataModel)) === JSON.stringify(canonical(expected.dataModel)),
            target + ': public data model differs from the build manifest');
    }
    const compiler = createCompiler({baseURL, timeoutMs: input.timeoutMs});
    const report = {status: 'running',
        scope: 'Compiler results; native byte identity and target execution are checked separately.',
        cells: [], capabilities};
    try {
        for (const expected of input.cells) {
            const detail = input.capabilities.targetDetails[expected.target];
            const fixture = input.fixtures.find(item => item.id === expected.id);
            check(fixture && fixture.language === expected.language, 'missing or mismatched fixture');
            const cell = {...expected, status: 'failed'};
            try {
                // Default filenames are target-specific. The existing CP/M API
                // suite separately exercises entrypoint/language inference.
                const result = await compiler.compile({target: cell.target,
                    language: cell.language, optimize: cell.optimize,
                    files: fixture.files, entrypoints: fixture.entrypoints});
                check(result.target === cell.target, 'compile returned the wrong target');
                check(result.language === cell.language, 'compile returned the wrong language');
                check(result.filename === expected.filename, 'wrong default artifact filename');
                check(result.artifact instanceof Uint8Array && result.artifact.length > 0,
                    'compile returned no artifact bytes');
                check(result.artifact.length <= detail.maxArtifactBytes,
                    'artifact exceeds its declared limit');
                check(Array.isArray(result.stages) && result.stages.length > 0,
                    'compile omitted its stage records');
                check(result.stages.every(stage => stage.exitCode === 0),
                    'successful compile contains a failed stage');
                const frontend = cell.language === 'algol68'
                    ? (['em24', 'minix68k'].includes(cell.target) ? 'em_a68s24' : 'em_a68s44')
                    : FRONTENDS[cell.language];
                check(result.stages.some(stage => stage.program === '/ack/lib/ack/' + frontend),
                    'compile omitted the selected language frontend');
                if (cell.language === 'fortran') {
                    check(result.stages.some(stage => stage.program === '/ack/lib/ack/em_cemcom.ansi'),
                        'Fortran translation did not continue through the ACK C frontend');
                }
                if (cell.runtimeProfile === 'm68000-soft-float-v1') {
                    const links = result.stages.find(stage => stage.program === '/ack/lib/ack/em_led');
                    const cv = result.stages.find(stage => stage.program === '/ack/lib/ack/minix68k/cv');
                    check(links?.args.includes('/ack/share/ack/minix68k/libem-softfloat.a') &&
                        !links.args.includes('/ack/share/ack/minix68k/libem.a'),
                        'Algol link did not select the software floating-point archive');
                    check(cv?.args.includes('=16384'), 'MINIX converter omitted the stack and heap reservation');
                }
                check(result.stages.every(stage => detail.stages.includes(stage.program)),
                    'compile invoked a stage outside the selected target');
                Object.assign(cell, {status: 'passed', artifactBase64: bytes64(result.artifact),
                    diagnostics: result.diagnostics, stages: result.stages, elapsedMs: result.elapsedMs});
            } catch (error) {
                cell.error = failureRecord(error);
            }
            report.cells.push(cell);
            await checkpoint(report, cell);
        }
        report.status = report.cells.every(cell => cell.status === 'passed') ? 'passed' : 'failed';
        return report;
    } finally {
        compiler.dispose();
    }
}
