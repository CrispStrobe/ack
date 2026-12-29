// Runtime-free EM load image, with one local word for byte I/O and a
// single initialized byte descriptor. Reserve eight bytes for LIN and FIL.
export function image(width, text, bytes = Buffer.alloc(8)) {
    if (bytes.length < 8 || bytes.length > 255 || bytes.length % width) {
        throw new RangeError('Invalid EM test data segment');
    }
    const header = Buffer.alloc(16 + 8 * width);
    [0xead, 1, 0, 3, width, width].forEach((value, i) => header.writeUInt16LE(value, 2 * i));
    [text.length, 1, 1, 0, 0, bytes.length].forEach((value, i) => header.writeUIntLE(value, 16 + width * i, width));
    const procedure = Buffer.alloc(2 * width);
    procedure[0] = width;
    return Buffer.concat([header, Buffer.from(text), Buffer.from([2, bytes.length]), bytes, procedure]);
}

export const mon = [0xfe, 0x59];
export const exit = value => [0x97, value >> 8, value & 255, 1, ...mon]; // loc value, loc 1, mon
