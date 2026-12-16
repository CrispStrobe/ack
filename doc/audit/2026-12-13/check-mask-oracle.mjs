import {readFileSync} from 'node:fs';
import {pathToFileURL} from 'node:url';
const current = await import(pathToFileURL(process.argv[2]));
const previous = await import(pathToFileURL(process.argv[3]));
const input = JSON.parse(readFileSync(0, 'utf8'));
const bytes = value => new Uint8Array(Buffer.from(value, 'base64'));
const requireValue = (condition, message) => { if (!condition) throw new Error(message); };
const observations = [];
const prepared = input.cases.map(item => ({...item, artifact: bytes(item.artifactBase64)}));
const masked = prepared.find(item => item.name === 'masked-fatal');
const zero = prepared.find(item => item.name === 'zero-fatal');
const maskedCore = bytes(masked.native.coreBase64), zeroCore = bytes(zero.native.coreBase64);
function observe(name, action, accepted) {
    let error;
    try { action(); } catch (caught) { error = caught.message; }
    requireValue(!error === accepted, name + ': unexpected acceptance/rejection: ' + error);
    observations.push({name, expectedAccepted: accepted, actualAccepted: !error, ...(error ? {error} : {})});
}
const withoutMask = fixture => {
    const result = {...fixture}; delete result.expectIgnoreMask; return result;
};
observe('previous-rejects-real-masked-core', () => previous.checkEm64CoreDump(masked, maskedCore), false);
observe('current-accepts-real-masked-core', () => current.checkEm64CoreDump(masked, maskedCore), true);
observe('default-zero-rejects-masked-core', () => current.checkEm64CoreDump(withoutMask(masked), maskedCore), false);
observe('explicit-zero-rejects-masked-core', () => current.checkEm64CoreDump({...masked, expectIgnoreMask: 0}, maskedCore), false);
observe('wrong-nonzero-mask-rejects-masked-core', () => current.checkEm64CoreDump({...masked, expectIgnoreMask: 1025}, maskedCore), false);
observe('default-zero-accepts-zero-core', () => current.checkEm64CoreDump(withoutMask(zero), zeroCore), true);
observe('explicit-zero-accepts-zero-core', () => current.checkEm64CoreDump(zero, zeroCore), true);
observe('nonzero-expectation-rejects-zero-core', () => current.checkEm64CoreDump({...zero, expectIgnoreMask: 1024}, zeroCore), false);
const invalidMasks = [-1, 65536, 1.5, true, false, null, '1024', [], {}];
for (const mask of invalidMasks) {
    observe('invalid-mask-' + JSON.stringify(mask),
        () => current.checkEm64CoreDump({...masked, expectIgnoreMask: mask}, maskedCore), false);
}
const packageIdentity = {manifestSha256: 'focused-native-adapter', source: {scope: 'native-adapter'},
    runner: {scope: 'native-adapter'}};
const publicCases = prepared.filter(item => item.name !== 'zero-fatal').map(({native, artifact, ...fixture}) => fixture);
let runnerCreations = 0;
const createRunner = () => {
    runnerCreations++;
    return {
        async run({artifact, files}) {
            const fixture = prepared.find(item => Buffer.from(item.artifact).equals(Buffer.from(artifact)));
            requireValue(fixture, 'adapter received unexpected image');
            if (fixture.model === 'em24') throw Object.assign(new Error('focused adapter EM24 refusal'), {code: 'UNSUPPORTED_OPTION'});
            const native = fixture.native;
            return {exitCode: native.status, stdout: bytes(native.stdoutBase64), stderr: bytes(native.stderrBase64),
                model: fixture.model, target: fixture.model, ...packageIdentity,
                files: {...files, ...(native.coreBase64 ? {'int.core': bytes(native.coreBase64)} : {})}};
        },
        dispose() {},
    };
};
for (const mask of invalidMasks) {
    const before = runnerCreations;
    const report = await current.qualifyEm64(createRunner, {package: packageIdentity,
        cases: [{...publicCases[0], expectIgnoreMask: mask}, ...publicCases.slice(1)]}, 'focused-native-adapter/');
    requireValue(report.status === 'failed' && /invalid expected ignore mask/.test(report.error?.message)
        && before === runnerCreations, 'invalid mask was not rejected before runner creation');
    observations.push({name: 'payload-invalid-mask-' + JSON.stringify(mask), rejectedBeforeRunnerCreation: true});
}
const report = await current.qualifyEm64(createRunner, {package: packageIdentity, cases: publicCases}, 'focused-native-adapter/');
requireValue(report.status === 'passed', JSON.stringify(report.error));
requireValue(report.controls.length === 5 && report.controls.every(row => row.status === 'passed'), 'five controls did not pass');
const result = {status: 'passed', observations, controls: report.controls, summary: report.summary,
    scope: 'Actual native SDK outputs replayed through JavaScript oracle with a native-result adapter; no Wasm or browser execution claimed.'};
console.log(JSON.stringify(result));
