// Shared by the Node and browser tests. Only the internal driver gets stop
// flags. The public compiler worker always performs the real final link.
const names = {k: 'em_cemcom.ansi', m: 'em_opt', s: 'ncg', so: 'top', o: 'as', out: 'em_led'};

function check(result, expected) {
  const actual = result.stages.map(stage => stage.program.split('/').at(-1));
  if (result.exitCode !== 0 || result.diagnostics !== '' ||
      result.stages.some(stage => stage.exitCode !== 0) ||
      actual.length !== expected.length || actual.some((name, i) => name !== expected[i])) {
    throw new Error(`Expected ${expected}, got ${actual}, status ${result.exitCode}: ${result.diagnostics}`);
  }
}

export async function buildStages(baseURL, {target, optimize, stops, output}, source) {
  const [{createCompiler}, {runCompilation}] = await Promise.all([
    import(new URL('ack.mjs', baseURL)),
    import(new URL('runtime.mjs', baseURL)),
  ]);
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
    const request = {language: 'c', target, optimize, files: {'mul.c': source}, entrypoints: ['mul.c'], output};
    const stages = ['cpp.ansi', ...stops.map(s => names[s]), target === 'em44' ? 'em_ass' : 'aslod'];
    await capture(output, stages, () => compiler.compile(request));
    for (const [i, suffix] of stops.entries()) {
      if (!Object.hasOwn(names, suffix)) throw new Error('Unknown stop: ' + suffix);
      await capture('mul.' + suffix, stages.slice(0, i + 2), () =>
        runCompilation(baseURL, {...request, entrypoints: ['-c.' + suffix, 'mul.c']}));
    }
    return {artifacts, failures};
  } finally {
    compiler.dispose();
  }
}
