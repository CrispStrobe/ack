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
  return result.artifact;
}

export async function buildStages(baseURL, {target, optimize, stops, output}, source) {
  const [{createCompiler}, {runCompilation}] = await Promise.all([
    import(new URL('ack.mjs', baseURL)),
    import(new URL('runtime.mjs', baseURL)),
  ]);
  const compiler = createCompiler({baseURL, timeoutMs: 60000});
  try {
    const request = {language: 'c', target, optimize, files: {'mul.c': source}, entrypoints: ['mul.c'], output};
    const stages = ['cpp.ansi', ...stops.map(s => names[s]), target === 'em44' ? 'em_ass' : 'aslod'];
    const artifacts = {[output]: check(await compiler.compile(request), stages)};
    for (const [i, suffix] of stops.entries()) {
      if (!Object.hasOwn(names, suffix)) throw new Error('Unknown stop: ' + suffix);
      const result = await runCompilation(baseURL, {...request, entrypoints: ['-c.' + suffix, 'mul.c']});
      artifacts['mul.' + suffix] = check(result, stages.slice(0, i + 2));
    }
    return artifacts;
  } finally {
    compiler.dispose();
  }
}
