/* A versioned line map for the unoptimized EM22 and EM44 Pascal replay. */

function failure(code, message) {
    return Object.assign(new Error(message), {code});
}

async function sha256(bytes) {
    const digest = await crypto.subtle.digest('SHA-256', bytes);
    return [...new Uint8Array(digest)].map(byte => byte.toString(16).padStart(2, '0')).join('');
}

function orderedOptions(value) {
    if (Array.isArray(value)) return value.map(orderedOptions);
    if (value && typeof value === 'object') {
        return Object.fromEntries(Object.keys(value).sort().map(key => [key, orderedOptions(value[key])]));
    }
    return value;
}

function wordBytes(target) {
    return target === 'em22' ? 2 : target === 'em44' ? 4 : 0;
}

function matchesModel(view, word) {
    return word && view.byteLength >= 16 + 8 * word && view.getUint16(0, true) === 0x0ead &&
        view.getUint16(4, true) === 0 && view.getUint16(6, true) === 3 &&
        view.getUint16(8, true) === word && view.getUint16(10, true) === word;
}

async function identity(request, artifact) {
    const {files, ...options} = structuredClone(request);
    const word = wordBytes(options.target);
    if (options.language !== 'pascal' || !word ||
        options.optimize !== 0 || options.lineNumbers !== true) {
        throw failure('UNSUPPORTED_DEBUG_BUILD', 'Use EM22 or EM44 Pascal with optimize: 0 and lineNumbers: true');
    }

    if (!matchesModel(new DataView(artifact.buffer, artifact.byteOffset, artifact.byteLength), word)) {
        throw failure('STALE_DEBUG_MAP', 'The linked image does not match the requested Pascal target');
    }
    const encoder = new TextEncoder();
    const sources = await Promise.all(Object.keys(files).sort().map(async file => {
        const source = files[file];
        const bytes = typeof source === 'string' ? encoder.encode(source) : new Uint8Array(source);
        return {file, sha256: await sha256(bytes)};
    }));
    return {options: orderedOptions(options), sources, imageSha256: await sha256(artifact)};
}

/** Call with the exact compile request and returned image. Spans use one-based lines. */
export async function makePascalDebugMap(request, artifact, spans) {
    const locations = structuredClone(spans);
    for (const {file, line} of Object.values(locations)) {
        const source = request.files[file];
        const text = typeof source === 'string' ? source :
            source instanceof Uint8Array ? new TextDecoder().decode(source) : '';
        if (!Object.hasOwn(request.files, file) || !Number.isSafeInteger(line) ||
            line < 1 || line > text.split(/\r\n|\n|\r/).length || !text.length) {
            throw failure('INVALID_DEBUG_SPAN', 'Each line must belong to a supplied source file');
        }
    }
    return {schemaVersion: 1, ...await identity(request, new Uint8Array(artifact)), spans: locations};
}

// util/int/read.c reads eight 16-bit fields, then eight pointer-sized fields.
// Each procedure at the end of the image has two pointer-sized entries.
// Share these bounds between the compiler's linker listing and the replay.
export function pascalProcedureTable(image, target) {
    const invalid = () => failure('INVALID_DEBUG_SYMBOLS', 'Expected a linked Pascal image for ' + target);
    const word = wordBytes(target);
    const header = 16 + 8 * word;
    const view = new DataView(image.buffer, image.byteOffset, image.byteLength);
    if (!matchesModel(view, word)) throw invalid();
    const read = offset => word === 2 ? view.getUint16(offset, true) : view.getUint32(offset, true);
    const textBytes = read(16);
    const count = read(16 + 2 * word);
    const table = image.length - count * 2 * word;
    if (!count || count > 16384 || table < header + textBytes) throw invalid();
    const entries = Array.from({length: count}, (_, i) => {
        const offset = table + 2 * word * i;
        const startPC = read(offset + word);
        if (startPC > textBytes) throw invalid();
        return {startPC, frameBytes: read(offset)};
    });
    return {word, textBytes, entries};
}

async function bindScalarSymbols(image, identity, debugSymbols) {
    const invalid = () => failure('INVALID_DEBUG_SYMBOLS', 'Expected bounded Pascal scalar-local metadata');
    if (identity.options.debugSymbols !== true || debugSymbols?.schemaVersion !== 1 ||
        !(debugSymbols.compactEm instanceof Uint8Array) || debugSymbols.compactEm.length > 1024 * 1024 ||
        !Array.isArray(debugSymbols.procedures) || debugSymbols.procedures.length > 16384) throw invalid();
    const {source, imageSha256, compactEm, compactEmSha256, procedures} = debugSymbols;
    if (!identity.sources.some(entry => entry.file === source) ||
        (identity.options.entrypoints && source !== identity.options.entrypoints[0]) || imageSha256 !== identity.imageSha256) {
        throw failure('STALE_DEBUG_SYMBOLS', 'The Pascal debug source or linked image changed');
    }
    const {word, entries, textBytes} = pascalProcedureTable(image, identity.options.target);
    const types = new Set([word === 2 ? 'int16' : 'int32', 'boolean', 'char']);
    const starts = [...new Set(entries.map(entry => entry.startPC))].sort((a, b) => a - b);
    const ends = new Map(starts.map((pc, i) => [pc, starts[i + 1] ?? textBytes]));
    let previousEnd = 0;
    let localCount = 0;
    const seen = new Set();
    const bound = [];
    for (const procedure of procedures) {
        if (!procedure || typeof procedure !== 'object') throw invalid();
        const {startPC, endPC, procedureIndex, frameBytes, locals, parameterBytes, parameters} = procedure;
        if (!Array.isArray(locals)) {
            throw failure('UNSUPPORTED_DEBUG_SYMBOLS', 'This compiler package does not decode Pascal locals');
        }
        const hasParameters = parameterBytes !== undefined || parameters !== undefined;
        if (hasParameters && (!Array.isArray(parameters) || !Number.isInteger(parameterBytes) ||
            parameterBytes < 0 || parameterBytes >= 2 ** (8 * word) || parameterBytes % word)) throw invalid();
        localCount += locals.length + (parameters?.length ?? 0);
        if (!Number.isInteger(procedureIndex) || procedureIndex < 0 || procedureIndex >= entries.length || seen.has(procedureIndex) ||
            entries[procedureIndex].frameBytes !== frameBytes ||
            entries[procedureIndex].startPC !== startPC || startPC < previousEnd ||
            (endPC !== startPC && endPC !== ends.get(startPC)) || localCount > 65536) throw invalid();
        const names = new Set();
        const validate = (entry, lower, upper) => {
            if (!entry || typeof entry !== 'object') throw invalid();
            const {name, offset, type} = entry;
            if (typeof name !== 'string' || !/^[a-z_][a-z0-9_]*$/.test(name) || names.has(name) ||
                !types.has(type) || !Number.isInteger(offset) || offset % word || offset < lower || offset > upper - word) throw invalid();
            names.add(name);
            return {name, offset, type};
        };
        seen.add(procedureIndex);
        previousEnd = endPC;
        bound.push({startPC, endPC, parameterBytes,
            locals: locals.map(entry => validate(entry, -frameBytes, 0)),
            parameters: parameters?.map(entry => validate(entry, 0, parameterBytes)) ?? []});
    }
    if (compactEmSha256 !== await sha256(Uint8Array.from(compactEm))) {
        throw failure('STALE_DEBUG_SYMBOLS', 'The Pascal debug compact EM changed');
    }
    return bound;
}

function readScalar(type, hex, word) {
    if (hex?.length !== word * 2 || !/^[0-9a-f]+$/.test(hex)) return null;
    const bytes = Uint8Array.from(hex.match(/../g), byte => parseInt(byte, 16));
    const view = new DataView(bytes.buffer);
    const value = word === 2 ? view.getInt16(0, true) : view.getInt32(0, true);
    if (type === 'int16' || type === 'int32') return value;
    if (value < 0 || value > (type === 'boolean' ? 1 : 255)) {
        throw failure('INVALID_DEBUG_LOCAL_VALUE', 'The Pascal frame word is outside the declared scalar range');
    }
    return type === 'boolean' ? value === 1 : String.fromCharCode(value);
}

/** Open a trusted map against the current request and image before running guest code. */
export async function openPascalDebugReplay({runner, request, artifact, map, instructionLimit, debugSymbols, clockMs}) {
    const image = new Uint8Array(artifact);
    const {schemaVersion, spans, ...expected} = structuredClone(map);
    if (schemaVersion !== 1) {
        throw failure('UNSUPPORTED_DEBUG_MAP', 'Expected a version 1 Pascal line map');
    }
    const actual = await identity(request, image);
    if (JSON.stringify(actual.options) !== JSON.stringify(orderedOptions(expected.options)) ||
        JSON.stringify(actual.sources) !== JSON.stringify(expected.sources) ||
        actual.imageSha256 !== expected.imageSha256) {
        throw failure('STALE_DEBUG_MAP', 'The compile inputs or linked image changed');
    }
    const procedures = debugSymbols === undefined ? null : await bindScalarSymbols(image, actual, debugSymbols);
    const word = wordBytes(actual.options.target);
    const runInputs = {artifact: image, instructionLimit, ...(clockMs === undefined ? {} : {clockMs})};
    const stops = new WeakMap();
    // A stop ends its worker. Keep cancellation on the replay so it also
    // applies between workers and never disposes the caller's shared runner.
    const session = new AbortController();
    const checkActive = () => {
        if (session.signal.aborted) {
            throw Object.assign(failure('ABORTED', 'Pascal replay cancelled'), {name: 'AbortError'});
        }
    };
    const execute = async (lineStop, options) => {
        checkActive();
        let signal = session.signal;
        if (options?.signal != null) {
            try {
                signal = AbortSignal.any([signal, options.signal]);
            } catch {
                throw failure('INVALID_REQUEST', 'signal must be an AbortSignal');
            }
        }
        const result = await runner.run({...runInputs, lineStop}, {...options, signal});
        checkActive();
        return result;
    };
    const readSymbol = async (stop, name, options, parameter) => {
        checkActive();
        const original = stops.get(stop);
        if (!original) throw failure('INVALID_DEBUG_STOP', 'Use a line stop from this Pascal replay');
        const scope = procedures.find(({startPC, endPC}) => startPC <= original.nextPC && original.nextPC < endPC);
        const symbols = parameter ? scope?.parameters : scope?.locals;
        const symbol = typeof name === 'string' && symbols?.find(item => item.name === name.toLowerCase());
        if (!symbol) throw parameter ? failure('UNKNOWN_DEBUG_PARAMETER', 'The current procedure has no supported value parameter by that name') :
            failure('UNKNOWN_DEBUG_LOCAL', 'The current procedure has no supported local by that name');
        const {file, line, events, frame, nextPC, instructionsExecuted} = original;
        const window = {offset: symbol.offset, length: word};
        const match = await execute({
            after: events - 1, breakpoints: [file ? {file, line} : line],
            ...(parameter ? {arguments: {...window, extent: scope.parameterBytes}} : {locals: window})
        }, options);
        const reached = match.lineStop;
        const bytes = parameter ? reached?.arguments : reached?.locals;
        if (!reached || reached.events !== events || reached.frame !== frame || reached.nextPC !== nextPC ||
            reached.instructionsExecuted !== instructionsExecuted || reached.line !== line || reached.file !== file ||
            bytes?.offset !== window.offset || bytes?.length !== window.length) {
            throw failure('STALE_DEBUG_STOP', 'Replay did not reach the same Pascal frame');
        }
        if (parameter && bytes.hex === null) {
            throw failure('UNAVAILABLE_DEBUG_PARAMETER', 'The current call has no verified argument window');
        }
        return {name: symbol.name, type: symbol.type, value: readScalar(symbol.type, bytes.hex, word)};
    };
    return {
        spans,
        cancel() {
            session.abort();
        },
        async run(lineStop, options) {
            const result = await execute(lineStop, options);
            if (procedures && result.lineStop) stops.set(result.lineStop, {...result.lineStop});
            return result;
        },
        ...(procedures && {
            readLocal: (stop, name, options) => readSymbol(stop, name, options, false),
            readParameter: (stop, name, options) => readSymbol(stop, name, options, true)
        })
    };
}
