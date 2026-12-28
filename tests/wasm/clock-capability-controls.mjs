/* Shared checks for the native adapter and Node and browser workers. */
function check(ok, message) {
    if (!ok) throw new Error(message);
}

async function rejects(pending, code) {
    try {
        await pending;
    } catch (error) {
        if (error.code === code) return;
        throw error;
    }
    throw new Error('Expected clock capability error ' + code);
}

// Linked exit(7) fixture used by the standalone packager.
const artifact = Uint8Array.from(
    'ad0e0100000003000200020000000000040002000100000000000800000000000701fe590301000000030000000000'
        .match(/../g), byte => parseInt(byte, 16));

export async function qualifyClockCapabilities(runner, supported) {
    let starts = 0;
    const options = {onProgress: event => { if (event.event === 'start') starts++; }};
    try {
        const pending = runner.probeClock('em22', options);
        // Wait for this rejection even if the subsequent busy assertion fails.
        void pending.catch(() => {});
        await rejects(runner.probeClock('em44'), 'BUSY');
        check(await pending === supported, 'Unexpected EM22 clock capability');
        check(await runner.probeClock('em44', options) === supported, 'Unexpected EM44 clock capability');
        check(starts === 0, 'A capability probe started a guest');
        await rejects(runner.probeClock('em24'), 'INVALID_REQUEST');
        await rejects(runner.probeClock('em22', {signal: AbortSignal.abort()}), 'ABORTED');
        const request = {artifact, clockMs: 2147483647999};
        if (supported) {
            check((await runner.run(request, options)).exitCode === 7, 'Fixed-clock guest changed exit status');
            check(starts === 1, 'Expected one fixed-clock guest start');
        } else {
            await rejects(runner.run(request, options), 'UNSUPPORTED_OPTION');
            check(starts === 0, 'Unsupported clock request started a guest');
        }
        check((await runner.run({artifact})).exitCode === 7, 'Plain run failed after the clock check');
    } finally {
        runner.dispose();
    }
    await rejects(runner.probeClock('em22'), 'DISPOSED');
    return {em22: supported, em44: supported, recovered: true};
}
