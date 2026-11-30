/* Standalone package editor; source and compiled artifacts stay in memory. */
import {createCompiler} from './ack.mjs';
import {getOfflineCompilerStatus, installOfflineCompiler} from './offline.mjs';

const packageURL = new URL('./', import.meta.url);
let compiler = createCompiler({baseURL: packageURL});
const app = document.querySelector('#app');
const form = document.querySelector('#compiler-form');
const language = document.querySelector('#language');
const filename = document.querySelector('#filename');
const source = document.querySelector('#source');
const compile = document.querySelector('#compile');
const cancel = document.querySelector('#cancel');
const download = document.querySelector('#download');
const status = document.querySelector('#status');
const progress = document.querySelector('#progress');
const diagnostics = document.querySelector('#diagnostics');
const offlineSave = document.querySelector('#offline-save');
const offlineStatus = document.querySelector('#offline-status');
const names = {c: 'C', pascal: 'Pascal', modula2: 'Modula-2', basic: 'ACK BASIC'};
const examples = {
    c: ['main.c', '#include <stdio.h>\nint main(void) { puts("ACK wasm C/CPM"); return 0; }\n'],
    pascal: ['main.p', "program hello(output);\nbegin writeln('ACK wasm Pascal/CPM') end.\n"],
    modula2: ['main.mod', 'MODULE hello;\nFROM InOut IMPORT WriteString, WriteLn;\nBEGIN\n  WriteString("ACK wasm Modula-2/CPM"); WriteLn\nEND hello.\n'],
    basic: ['main.bas', '10 PRINT "ACK wasm BASIC/CPM"\n20 END\n'],
};
let active = null;
let artifactURL = null;
let savingOffline = false;
let offlineSupported = true;

function clearArtifact() {
    if (artifactURL) URL.revokeObjectURL(artifactURL);
    artifactURL = null;
    download.hidden = true;
    download.removeAttribute('href');
    delete app.dataset.resultLanguage;
    delete app.dataset.resultBytes;
}

function busy(value) {
    for (const input of [language, filename, source, compile]) input.disabled = value;
    cancel.disabled = !value;
    offlineSave.disabled = value || savingOffline || !offlineSupported;
    form.setAttribute('aria-busy', String(value));
}

function edited() {
    clearArtifact();
    app.dataset.phase = 'idle';
    delete app.dataset.errorCode;
    diagnostics.textContent = '';
    progress.textContent = '';
    status.textContent = 'Ready to compile.';
}

language.addEventListener('change', () => {
    [filename.value, source.value] = examples[language.value];
    edited();
});
filename.addEventListener('input', edited);
source.addEventListener('input', edited);
cancel.addEventListener('click', () => active?.abort());

form.addEventListener('submit', async event => {
    event.preventDefault();
    if (active || savingOffline) return;
    clearArtifact();
    const selectedLanguage = language.value;
    const controller = new AbortController();
    active = controller;
    busy(true);
    app.dataset.phase = 'running';
    delete app.dataset.errorCode;
    diagnostics.textContent = '';
    progress.textContent = '';
    status.textContent = `Compiling ${names[selectedLanguage]}…`;
    try {
        const result = await compiler.compile({
            language: selectedLanguage,
            files: {[filename.value]: source.value},
            entrypoints: [filename.value],
            output: 'program.com',
            optimize: 0,
        }, {
            signal: controller.signal,
            onProgress(event) {
                // Compiler names, diagnostics and source-derived strings are text.
                progress.textContent = `${event.event}: ${event.stage}`;
            },
        });
        if (result.language !== selectedLanguage || !(result.artifact instanceof Uint8Array)) {
            throw new Error('Compiler returned an unexpected language or artifact type');
        }
        artifactURL = URL.createObjectURL(new Blob([result.artifact], {type: 'application/octet-stream'}));
        download.href = artifactURL;
        download.download = result.filename;
        download.textContent = `Download ${result.filename}`;
        download.hidden = false;
        diagnostics.textContent = result.diagnostics || 'No diagnostics.';
        app.dataset.resultLanguage = result.language;
        app.dataset.resultBytes = String(result.artifact.byteLength);
        app.dataset.phase = 'succeeded';
        status.textContent = `Compiled ${names[result.language]}: ${result.artifact.byteLength} bytes.`;
    } catch (error) {
        clearArtifact();
        app.dataset.errorCode = error.code || 'ERROR';
        diagnostics.textContent = error.diagnostics || error.message || String(error);
        app.dataset.phase = error.code === 'ABORTED' ? 'cancelled' : 'failed';
        status.textContent = error.code === 'ABORTED' ? 'Compilation cancelled.' : 'Compilation failed.';
    } finally {
        active = null;
        busy(false);
    }
});

window.addEventListener('pagehide', () => {
    compiler.dispose();
    clearArtifact();
});
[filename.value, source.value] = examples.c;
busy(false);
edited();

function showOffline(result) {
    app.dataset.offline = result.state;
    delete app.dataset.offlineVersion;
    if (result.manifestSha256) app.dataset.offlineVersion = result.manifestSha256;
    offlineSupported = result.state !== 'unsupported';
    offlineSave.disabled = !!active || savingOffline || !offlineSupported;
    offlineSave.textContent = result.state === 'ready' || result.state === 'update-ready'
        ? 'Check for compiler updates' : 'Save compiler offline';
    if (result.state === 'ready') {
        offlineStatus.textContent = 'Compiler saved. Reopen this page to compile without a connection.';
    } else if (result.state === 'update-ready') {
        offlineStatus.textContent = 'Updated compiler saved. Close all pages using this compiler, then reopen it to use the update.';
    } else if (result.state === 'available') {
        offlineStatus.textContent = 'The compiler is not saved for offline use on this browser.';
    } else {
        offlineStatus.textContent = result.message || 'Offline compiler is unavailable. Reconnect and retry.';
    }
}

async function inspectOffline() {
    try { showOffline(await getOfflineCompilerStatus({baseURL: packageURL})); }
    catch (error) { showOffline({state: 'failed', message: error.message}); }
}

offlineSave.addEventListener('click', async () => {
    if (active || savingOffline || !offlineSupported) return;
    savingOffline = true;
    offlineSave.disabled = true;
    compile.disabled = true;
    app.dataset.offline = 'saving';
    offlineStatus.textContent = 'Downloading and checking the compiler…';
    try {
        const result = await installOfflineCompiler({baseURL: packageURL, onProgress(event) {
            if (event.phase === 'saving') {
                offlineStatus.textContent = `Saving compiler: ${event.completed} of ${event.total} files checked.`;
            }
        }});
        showOffline(result);
    } catch (error) {
        showOffline({state: error.code === 'OFFLINE_UNSUPPORTED' ? 'unsupported' : 'failed',
            message: error.message + ' Reconnect and retry.'});
    } finally {
        savingOffline = false;
        compile.disabled = false;
        offlineSave.disabled = !offlineSupported;
    }
});

window.addEventListener('pageshow', event => {
    if (event.persisted) {
        compiler = createCompiler({baseURL: packageURL});
        active = null;
        busy(false);
        edited();
        void inspectOffline();
    }
});
void inspectOffline();
