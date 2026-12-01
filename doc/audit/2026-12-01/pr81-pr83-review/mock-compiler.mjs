export async function createCompiler() {
  return {
    platforms: ['stc12', 'stc15', 'stc15w', 'stc89', 'mcs51', 'z80bench'],
    async compile({platform, filename}) {
      const success = platform === 'stc12' && filename === 'blink.c';
      return {success, base64: success ? 'AQ==' : '', elapsedMs: 0,
        log: success ? '' : 'controlled unexpected compiler failure'};
    },
  };
}
