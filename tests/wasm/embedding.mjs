/* A small consumer of the public API, served separately from its nested assets. */
import {createCompiler} from '../assets/compiler/ack.mjs';

const packageURL = new URL('../assets/compiler/', import.meta.url);
const compiler = createCompiler({baseURL: packageURL});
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
const names = {c: 'C', pascal: 'Pascal', modula2: 'Modula-2', basic: 'ACK BASIC', fortran: 'Fortran 77', occam: 'Occam'};
const examples = {
    c: ['main.c', '#include <stdio.h>\nint main(void) { puts("ACK wasm C/CPM"); return 0; }\n'],
    pascal: ['main.p', "program hello(output);\nbegin writeln('ACK wasm Pascal/CPM') end.\n"],
    modula2: ['main.mod', 'MODULE hello;\nFROM InOut IMPORT WriteString, WriteLn;\nBEGIN\n  WriteString("ACK wasm Modula-2/CPM"); WriteLn\nEND hello.\n'],
    basic: ['main.bas', '10 PRINT "ACK wasm BASIC/CPM"\n20 END\n'],
    fortran: ['main.f', "      PROGRAM HELLO\n      WRITE (*, '(A)') 'ACK wasm Fortran'\n      END\n"],
    occam: ['main.ocm', "output ! 'A'; 'C'; 'K'; '*n'\n"],
};
let active = null;
let artifactURL = null;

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
    if (active) return;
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
