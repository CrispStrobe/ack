import {createEmRunner} from './em.mjs';

export async function qualify(read) {
    const runner = createEmRunner();
    const rows = [];
    try {
        for (const [file, stops, full, exit] of [
            ['straight', [[10, 35], [50, 175], [100, 350]], 103, 7],
            ['resume-trap', [[4, 8], [5, 14], [6, 10], [8, 12]], 9, 7],
            ['trap22', [[4, 8], [5, 14], [6, 10], [8, 12]], 9, 7],
            ['status152', [], 3, 152],
        ]) {
            const artifact = await read(file + '.out');
            for (const [count, pc] of stops) {
                let stop;
                try { await runner.run({artifact, instructionLimit: count}); }
                catch (error) { stop = error; }
                if (!stop || stop.code !== 'INSTRUCTION_LIMIT' || stop.exitCode !== 152 ||
                    stop.instructionsExecuted !== count || stop.nextPC !== pc ||
                    !new TextDecoder().decode(stop.stderr).endsWith(
                        `(${count} executed, next EM PC ${pc})\n`)) {
                    throw Error(`unexpected ${file}/${count} stop: ${stop?.code} ${stop?.nextPC}`);
                }
                rows.push({file, limit: count, code: stop.code, executed: stop.instructionsExecuted, nextPC: stop.nextPC});
            }
            const result = await runner.run({artifact, instructionLimit: full});
            if (result.exitCode !== exit || result.stdout.length || result.stderr.length ||
                result.model !== (file === 'trap22' ? 'em22' : 'em44')) {
                throw Error(`unexpected ${file} exit ${result.exitCode}, model ${result.model}`);
            }
            rows.push({file, limit: full, exitCode: result.exitCode, model: result.model});
        }
        return rows;
    } finally { runner.dispose(); }
}
