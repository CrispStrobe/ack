/* Runs compilations off the page's main thread: post a compile() request,
 * receive its result object. */
import { createCompiler } from './ack-i51.mjs';

const compiler = createCompiler({ baseURL: new URL('./', import.meta.url) });
self.addEventListener('message', async event => {
  const { id, request } = event.data;
  try {
    self.postMessage({ id, result: await (await compiler).compile(request) });
  } catch (error) {
    self.postMessage({ id, result: { success: false, hex: '', errors: [{ line: 0, message: String(error.message || error) }], log: String(error.stack || error) } });
  }
});
