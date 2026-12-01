/* Playwright browser entry. Serving, observation and retained native-byte
 * oracles are owned by scripts/test-wasm-i51.py, as in the main Wasm gate.
 * There is no separate Chrome/CDP implementation or compiler build here. */
import {assertImage, qualifyI51} from './i51-contract.mjs';

export async function runI51Browser() {
    const baseURL = location.origin + '/package/';
    const {createCompiler, compile: compileOnce} = await import(new URL('ack-i51.mjs', baseURL));
    const input = await (await fetch('/cases.json')).json();
    let ticks = 0;
    const timer = setInterval(() => ticks++, 10);
    try {
        const report = await qualifyI51(createCompiler, compileOnce, input, baseURL, location.origin, (progress, item) => {
            if ((progress.cells.length + progress.controls.length) % 8 === 0 || item.status !== 'passed') {
                return window.saveI51Progress(progress);
            }
        });
        report.mainThreadTimerTicks = ticks;
        return report;
    } finally { clearInterval(timer); }
}

async function blinkOracle() {
    const input = await (await fetch('/cases.json')).json();
    const expected = input.cells.find(cell => cell.kind === 'blink' && cell.request.platform === 'mcs51' &&
        cell.request.optimize === 1);
    if (!expected) throw new Error('Missing native blink oracle');
    return {input, expected, detail: input.capabilities.targetDetails.mcs51};
}

export async function runI51Demo() {
    const {expected, detail} = await blinkOracle();
    if (document.getElementById('source')?.value !== expected.request.source) {
        throw new Error('Packaged demo did not load the actual blink source asset');
    }
    if (document.getElementById('compile')?.disabled || typeof window.ackCompile !== 'function') {
        throw new Error('Packaged demo did not initialize its compiler');
    }
    return {id: 'demo-compile', status: 'passed',
        ...assertImage(await window.ackCompile(expected.request), expected, detail)};
}

export async function runI51LegacyWorker() {
    const {input, expected, detail} = await blinkOracle();
    const worker = new Worker(new URL('/package/i51-worker.mjs', location.href), {type: 'module'});
    let timer;
    try {
        const result = await new Promise((resolve, reject) => {
            timer = setTimeout(() => reject(new Error('Legacy worker did not return within its deadline')),
                input.timeoutMs + 5000);
            worker.addEventListener('error', event => reject(new Error(event.message || 'Legacy worker failed')));
            worker.addEventListener('messageerror', () => reject(new Error('Legacy worker returned an invalid message')));
            worker.addEventListener('message', event => {
                if (event.data?.id !== 'native-blink') return reject(new Error('Legacy worker returned the wrong request id'));
                if (event.data.error) return reject(new Error('Legacy worker failed: ' + JSON.stringify(event.data.error)));
                resolve(event.data.result);
            });
            worker.postMessage({id: 'native-blink', request: expected.request, options: {timeoutMs: input.timeoutMs}});
        });
        return {id: 'legacy-worker-compile', status: 'passed', ...assertImage(result, expected, detail)};
    } finally { clearTimeout(timer); worker.terminate(); }
}
