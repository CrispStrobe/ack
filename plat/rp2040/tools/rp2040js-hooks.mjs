/**
 * A solve hook so that bw-board's rp2040js adapter — imported from outside
 * this package — resolves its bare `rp2040js` import to the copy installed
 * for the RP2040 platform tools (plat/rp2040/tools/node_modules, or the
 * scratch install under .obj/tools/npm used by the tests).
 *
 * Without it a fresh checkout cannot import the adapter at all; with it the
 * loader is still bw-board's own bootFromFlash(), not a copy of it.
 */
import { pathToFileURL } from 'node:url';
import { existsSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const HERE = dirname(fileURLToPath(import.meta.url));
const CANDIDATES = [
  join(HERE, 'node_modules', 'rp2040js', 'dist', 'esm', 'index.js'),
  join(HERE, '..', '..', '..', '.obj', 'tools', 'npm', 'node_modules', 'rp2040js', 'dist', 'esm', 'index.js'),
];

export async function resolve(specifier, context, next) {
  if (specifier === 'rp2040js') {
    const path = CANDIDATES.find(existsSync);
    if (!path) throw new Error('rp2040js is not installed: run `npm install` in plat/rp2040/tools');
    return { url: pathToFileURL(path).href, shortCircuit: true };
  }
  return next(specifier, context);
}
