// Shared by the Node and browser tests. Only the internal driver gets stop
// flags. The public compiler worker always performs the real final link.
const frontends = {c: ['cpp.ansi', 'em_cemcom.ansi'], pascal: ['em_pc'], modula2: ['em_m2']};
const names = {m: 'em_opt', s: 'ncg', so: 'top', o: 'as', out: 'em_led'};

function check(result, expected) {
  const actual = result.stages.map(stage => stage.program.split('/').at(-1));
  if (result.exitCode !== 0 || result.diagnostics !== '' ||
      result.stages.some(stage => stage.exitCode !== 0) ||
      actual.length !== expected.length || actual.some((name, i) => name !== expected[i])) {
    throw new Error(`Expected ${expected}, got ${actual}, status ${result.exitCode}: ${result.diagnostics}`);
  }
}

// A CP/M build requests up to six independent driver stops. Running
// them in the page keeps several Wasm heaps alive until the next GC.
// Use the package's single-use worker for each stop in browsers.
async function replay(baseURL, request) {
  if (typeof window === 'undefined') {
    const {runCompilation} = await import(new URL('runtime.mjs', baseURL));
    return runCompilation(baseURL, request);
  }
  const worker = new Worker(new URL('worker.mjs', baseURL), {type: 'module'});
  let timer;
  try {
    return await new Promise((resolve, reject) => {
      timer = setTimeout(() => reject(new Error('Driver stop timed out')), 60000);
      worker.onerror = event => reject(new Error(event.message || 'Driver worker failed'));
      worker.onmessageerror = () => reject(new Error('Invalid driver message'));
      worker.onmessage = ({data}) => {
        if (data.type === 'result') resolve(data.result);
        if (data.type === 'error') reject(Object.assign(new Error(data.error.message), data.error));
      };
      worker.postMessage({type: 'compile', baseURL: String(baseURL), request});
    });
  } finally {
    clearTimeout(timer);
    worker.terminate();
  }
}

export async function buildStages(baseURL, {language, fixture, target, optimize, stops, output}, source) {
  if (!Object.hasOwn(frontends, language) || stops[0] !== 'k' ||
      stops.slice(1).some(s => !Object.hasOwn(names, s))) throw new Error('Unknown frontend or stop');
  const frontend = frontends[language];
  const {createCompiler} = await import(new URL('ack.mjs', baseURL));
  const compiler = createCompiler({baseURL, timeoutMs: 60000});
  const artifacts = {};
  const failures = [];
  // Each stop is an independent run of the driver. A failed worker link
  // must not hide successful earlier stages, or vice versa.
  async function capture(file, expected, compile) {
    let result;
    try {
      result = await compile();
      if (result.artifact?.byteLength) artifacts[file] = result.artifact;
      else throw new Error(result.diagnostics || 'No artifact returned');
      check(result, expected);
    } catch (error) {
      const {exitCode = null, stages = []} = result ?? error;
      failures.push({file, exitCode, message: error.message,
        stages: stages.map(({program, exitCode}) => ({program, exitCode}))});
    }
  }
  try {
    const request = {language, target, optimize, files: {[fixture]: source}, entrypoints: [fixture], output};
    const stages = [...frontend, ...stops.slice(1).map(s => names[s]), target === 'em44' ? 'em_ass' : 'aslod'];
    await capture(output, stages, () => compiler.compile(request));
    for (const [i, suffix] of stops.entries()) {
      await capture('mul.' + suffix, stages.slice(0, i + frontend.length), () =>
        replay(baseURL, {...request, entrypoints: ['-c.' + suffix, fixture]}));
    }
    return {artifacts, failures};
  } finally {
    compiler.dispose();
  }
}
