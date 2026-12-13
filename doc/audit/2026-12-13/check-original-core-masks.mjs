import {readFileSync} from 'node:fs';
import {pathToFileURL} from 'node:url';
const {checkEm64CoreDump} = await import(pathToFileURL(process.argv[2]));
const {checkEm64CoreDump: oldCheck} = await import(pathToFileURL(process.argv[3]));
const input = JSON.parse(readFileSync(0, 'utf8'));
const result = [];
for (const item of input) {
    const artifact = new Uint8Array(Buffer.from(item.artifactBase64, 'base64'));
    const core = new Uint8Array(Buffer.from(item.coreHex, 'hex'));
    const fixture = {...item.fixture, artifact};
    const header = checkEm64CoreDump(fixture, core);
    let oldError, wrongMaskRejected = false;
    try { oldCheck(fixture, core); } catch (error) { oldError = error.message; }
    try { checkEm64CoreDump({...fixture, expectIgnoreMask: fixture.expectIgnoreMask ^ 1}, core); }
    catch { wrongMaskRejected = true; }
    if (!wrongMaskRejected) throw new Error('opposite-mask expectation was accepted');
    result.push({name: fixture.name, expectIgnoreMask: fixture.expectIgnoreMask,
        observedIgnoreMask: header.IgnMask, previousOracleAccepted: !oldError,
        ...(oldError ? {previousOracleError: oldError} : {}), wrongMaskRejected});
}
console.log(JSON.stringify(result));
