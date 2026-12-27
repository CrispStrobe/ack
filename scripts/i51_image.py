"""Decode ACK i51 link output and validate the corresponding Intel HEX image."""
import re
import shlex
import struct


def converter_limits(path):
    """Read the actual cv block; its values are checked against linked symbols."""
    match = re.search(r'^name cv\s*\n(.*?)^end\s*$', path.read_text(), re.M | re.S)
    if not match:
        raise ValueError('platform description has no cv block')
    lines = [line.split('#', 1)[0].strip() for line in match[1].splitlines()]
    arguments = [line[5:] for line in lines if line.startswith('args ')]
    if len(arguments) != 1:
        raise ValueError('expected one converter argument list')
    words = shlex.split(arguments[0])
    result = {}
    for option, name in (('-m', 'ram'), ('-l', 'rom')):
        positions = [i for i, word in enumerate(words) if word == option]
        if len(positions) == 1 and positions[0] + 1 < len(words):
            result[name] = int(words[positions[0] + 1], 0)
        else:
            result[name] = None
    result['arguments'] = words
    return result


def linked_image(path):
    """Decode the documented h/out.h disk format, independently of aslod."""
    raw = path.read_bytes()
    header = struct.unpack_from('<6H2I', raw)
    magic, stamp, flags, count, relocations, _, _, _ = header
    if magic != 0x0202 or stamp != 0 or flags & 4 or relocations or count not in (4, 5, 7):
        raise ValueError('expected a fully linked ACK object with four/five/seven sections')
    sections = []
    for index in range(count):
        values = struct.unpack_from('<5I', raw, 20 + 20 * index)
        section = dict(zip(('base', 'size', 'fileOffset', 'fileLength', 'alignment'), values))
        if (section['fileLength'] > section['size'] or
                section['fileOffset'] + section['fileLength'] > len(raw) or
                section['alignment'] < 1):
            raise ValueError('invalid linked section bounds')
        sections.append(section)
    text, rom, data, bss = sections[:4]
    if bss['fileLength'] or bss['base'] != data['base'] + data['size']:
        raise ValueError('expected adjacent DATA and uninitialized BSS')
    if text['base'] != 0 or rom['base'] < text['size']:
        raise ValueError('expected i51 code starting at zero, followed by ROM')
    if count >= 5 and (sections[4]['base'] != bss['base'] + bss['size'] or
                       sections[4]['size'] != 0):
        raise ValueError('end section does not agree with the BSS boundary')
    # seven: variables in idata (mach/i51/README section 2), initialised
    # (their values follow DATA's in the image), then cleared
    parts = [(text, rom['base']), (rom, rom['size']), (data, data['size'])]
    if count == 7:
        idata, ibss = sections[5:7]
        if ibss['fileLength'] or ibss['base'] != idata['base'] + idata['size']:
            raise ValueError('expected adjacent IDATA and uninitialized IBSS')
        parts.append((idata, idata['size']))
    image = bytearray()
    for section, size in parts:
        offset, length = section['fileOffset'], section['fileLength']
        image.extend(raw[offset:offset + length])
        image.extend(bytes(size - length))
    return sections, bytes(image)


def hex_image(path):
    image = bytearray()
    ended = False
    for line in path.read_text().splitlines():
        if not line.startswith(':') or ended:
            raise ValueError('invalid or trailing Intel HEX record')
        record = bytes.fromhex(line[1:])
        if len(record) < 5 or len(record) != record[0] + 5 or sum(record) % 256:
            raise ValueError('invalid Intel HEX length/checksum')
        if record[3] == 1:
            if record != bytes.fromhex('00000001ff'):
                raise ValueError('invalid Intel HEX end record')
            ended = True
        elif record[3] == 0:
            if int.from_bytes(record[1:3], 'big') != len(image):
                raise ValueError('noncontiguous Intel HEX image')
            image.extend(record[4:-1])
        else:
            raise ValueError('unexpected Intel HEX record type')
    if not ended:
        raise ValueError('missing Intel HEX end record')
    return bytes(image)
