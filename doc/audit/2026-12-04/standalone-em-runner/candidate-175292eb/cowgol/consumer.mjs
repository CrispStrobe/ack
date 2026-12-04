// The compile branch uses the real packaged Cowgol and ACK compilers in Node.
// All five engines receive the same linked image.
export async function run(runnerURL, image) {
    const {createEmRunner} = await import(runnerURL);
    const runner = createEmRunner();
    try {
        const result = await runner.run({artifact: image});
        return {exitCode: result.exitCode, model: result.model, stdout: new TextDecoder().decode(result.stdout),
            stderr: new TextDecoder().decode(result.stderr), files: Object.keys(result.files),
            manifestSha256: result.manifestSha256, runner: result.runner, source: result.source};
    } finally { runner.dispose(); }
}

if (typeof process !== 'undefined' && process.versions?.node) {
    const {readFile, writeFile} = await import('node:fs/promises');
    const {pathToFileURL} = await import('node:url');
    const [mode, work, out] = process.argv.slice(2);
    if (mode === 'compile') {
        const cow = pathToFileURL(work + '/cowgol/');
        const ack = pathToFileURL(work + '/ack/');
        const {compileCowgolEm} = await import(new URL('cowgol-em.mjs', cow));
        const {createCompiler} = await import(new URL('ack.mjs', ack));
        const source = await readFile(out + '/edges.test.cow', 'utf8');
        const framework = await readFile(out + '/tests/_framework.coh', 'utf8');
        const frontend = await compileCowgolEm(source, {model: 'em44', filename: 'edges.test.cow',
            runtime: JSON.parse(await readFile(new URL('runtime.json', cow), 'utf8')),
            files: {'tests/_framework.coh': framework}, includePaths: ['.']});
        await writeFile(out + '/edges.e', frontend.em);
        const compiler = createCompiler();
        try {
            const link = await compiler.compile({language:'em', model:'em44', runtime:'c', target:'em44',
                optimize:0, files:{'program.e':frontend.em}});
            await writeFile(out + '/edges.em44.out', link.artifact);
            console.log(JSON.stringify({tools:link.stages.map(s=>s.program), includes:frontend.includeOrder}));
        } finally { compiler.dispose(); }
    } else {
        const item = await run(pathToFileURL(work + '/site/runner/em.mjs'), await readFile(out + '/edges.em44.out'));
        console.log(JSON.stringify({...item, engine: process.version}));
    }
}
