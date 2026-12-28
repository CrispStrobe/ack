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

// Linked exit(7) images from exit_image() in scripts/package-native-em-runner.py.
const exitImages = {
    em22: 'ad0e0100000003000200020000000000040002000100000000000800000000000701fe590301000000030000000000',
    em44: 'ad0e01000000030004000400000000000400000002000000010000000000000000000000080000000000000000000000' +
        '0701fe5903010000000000010000000000000000000000'
};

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
        for (const [model, hex] of Object.entries(exitImages)) {
            const artifact = Uint8Array.from(hex.match(/../g), byte => parseInt(byte, 16));
            const previousStarts = starts;
            const request = {artifact, clockMs: 2147483647999};
            if (supported) {
                const result = await runner.run(request, options);
                check(result.model === model && result.exitCode === 7, model + ' fixed-clock guest result changed');
                check(starts === previousStarts + 1, 'Expected one ' + model + ' fixed-clock guest start');
            } else {
                await rejects(runner.run(request, options), 'UNSUPPORTED_OPTION');
                check(starts === previousStarts, 'Unsupported clock request started an ' + model + ' guest');
            }
            const recovered = await runner.run({artifact});
            check(recovered.model === model && recovered.exitCode === 7, model + ' plain run failed after the clock check');
        }
    } finally {
        runner.dispose();
    }
    await rejects(runner.probeClock('em22'), 'DISPOSED');
    return {em22: supported, em44: supported, recovered: true};
}
