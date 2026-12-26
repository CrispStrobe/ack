/* Host-independent file records, including the first unsafe JS integer. */
import assert from 'node:assert/strict';
import {EM_LIMITS, encodeEm64Records, decodeEm64Records} from '../../wasm/em.mjs';

const records = [
  {kind: 'I', decimal: '-9223372036854775808'},
  {kind: 'I', decimal: '9223372036854775807'},
  {kind: 'I', decimal: '-1'},
  {kind: 'U', decimal: '18446744073709551615'},
  {kind: 'U', decimal: '9007199254740993'},
  {kind: 'U', decimal: '0'},
];
const kinds = records.map(record => record.kind);
const bytes = encodeEm64Records(JSON.parse(JSON.stringify(records)));
assert.equal(Buffer.from(bytes).toString('hex'),
  '0000000000000080ffffffffffffff7fffffffffffffffffffffffffffffffff01000000000020000000000000000000');
const padded = new Uint8Array(bytes.length + 2);
padded.set(bytes, 1);
assert.deepEqual(decodeEm64Records(padded.subarray(1, -1), kinds), records);
assert.deepEqual(decodeEm64Records(encodeEm64Records([]), []), []);

const invalid = {code: 'INVALID_REQUEST'};
for (const decimal of [0, Number(9007199254740993n), 1n, null, '', '00', '-0', '+1', ' 1',
                       '1\n', '0x10', '1e3', '1.0', '１２', '-9223372036854775809', '9223372036854775808']) {
  assert.throws(() => encodeEm64Records([{kind: 'I', decimal}]), invalid);
}
for (const record of [null, {}, {kind: 'U', decimal: '-1'}, {kind: 'U', decimal: '18446744073709551616'},
                      {kind: 'i', decimal: '1'}, {...records[0], unexpected: true}]) {
  assert.throws(() => encodeEm64Records([record]), invalid);
}
assert.throws(() => encodeEm64Records(new Array(1)), invalid);
assert.throws(() => encodeEm64Records(new Array(EM_LIMITS.fileBytes / 8 + 1)), {code: 'INPUT_LIMIT'});
assert.throws(() => decodeEm64Records(new Uint8Array(8), ['unknown']), invalid);
assert.throws(() => decodeEm64Records(new Uint8Array(8), new Array(1)), invalid);
assert.throws(() => decodeEm64Records(new Uint8Array(8), 'I'), invalid);
assert.throws(() => decodeEm64Records(bytes.buffer, kinds), invalid);
for (const delta of [-8, -1, 1, 8]) {
  assert.throws(() => decodeEm64Records(new Uint8Array(bytes.length + delta), kinds), invalid);
}
console.log('EM64 typed file records passed');
