#!/usr/bin/env python3
"""Check that EM44 Pascal emits named locals and links with -g."""

import os
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory


SOURCE = """program framedebug(output);
procedure inspect;
var first, second: integer;
begin
  first := 16909060;
  second := -7;
  writeln(first + second:1)
end;
begin
  inspect
end.
"""

SCOPED_SOURCE = """program ownership(output);
procedure left;
  procedure inspect;
  var x: integer;
  begin
    x := 11;
    {$I 'print.p.inc'}
  end;
begin
  inspect
end;
procedure right;
  procedure inspect;
  var other, x: integer;
  begin
    other := 17;
    x := 22;
    {$I 'print.p.inc'}
    writeln(other:1)
  end;
begin
  inspect
end;
begin
  left;
  right
end.
"""


def main(staging):
    staging = Path(staging).resolve()
    ack = staging / 'bin/ack'
    tools = staging / 'lib/ack'
    env = {**os.environ, 'ACKDIR': str(staging)}

    with TemporaryDirectory(prefix='ack-pascal-symbols-') as name:
        directory = Path(name)
        (directory / 'frame.p').write_text(SOURCE, encoding='ascii')

        def run(*command):
            return subprocess.check_output(command, cwd=directory, env=env, timeout=30)

        flags = ('-mem44', '-O0', '-NL')
        run(ack, *flags, '-g', '-c.k', '-o', 'frame.k', 'frame.p')
        run(tools / 'em_decode', 'frame.k', 'frame.e')
        compact = (directory / 'frame.e').read_text(encoding='ascii')
        integer = re.search(r"^ mes 12,'integer:t(\d+);\\000',128,4,0$", compact, re.M)
        assert integer, 'missing four-byte integer type'
        assert r" mes 12,'lineending:c=c10;\000',128,4,0" in compact
        scope = re.search(r"^ mes 12,'inspect:Q.*\n((?: mes 12,.*\n)*) pro \$inspect,", compact, re.M)
        assert scope, 'missing inspect procedure symbols'
        for symbol, offset in (('first', -4), ('second', -8)):
            assert f" mes 12,'{symbol}:{integer[1]};\\000',128,0,{offset}" in scope[1]

        for options in ((), ('-g',)):
            run(ack, *flags, *options, '-o', 'frame.out', 'frame.p')
            assert run(tools / 'em_int', 'frame.out') == b'16909053\n'

        (directory / 'ownership.p').write_text(SCOPED_SOURCE, encoding='ascii')
        (directory / 'print.p.inc').write_text('    writeln(x:1);\n', encoding='ascii')
        run(ack, *flags, '-g', '-c.k', '-o', 'ownership.k', 'ownership.p')
        run(tools / 'em_decode', 'ownership.k', 'ownership.e')
        scoped = (directory / 'ownership.e').read_text(encoding='ascii')
        # The display name is the same, but each N_FUN must reference its own PRO.
        procedures = re.findall(
            r"^ mes 12,'inspect:Q[^']*',36,2,\$(\w+)\n"
            r"((?: mes 12,.*\n)*) pro \$(\w+),", scoped, re.M)
        assert len(procedures) == 2, 'missing nested procedure symbol records'
        assert procedures[0][0] != procedures[1][0], 'duplicate nested procedure references'
        for (reference, local_records, definition), offset in zip(procedures, (-4, -8)):
            assert reference == definition, (reference, definition)
            assert re.search(rf"^ mes 12,'x:\d+;\\000',128,0,{offset}$", local_records, re.M)
        run(ack, *flags, '-g', '-o', 'ownership.out', 'ownership.p')
        assert run(tools / 'em_int', 'ownership.out') == b'11\n22\n17\n'

    print('EM44 Pascal debug symbols match the named locals and their generated procedures')


if __name__ == '__main__':
    main(sys.argv[1])
