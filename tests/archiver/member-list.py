#!/usr/bin/env python3
"""Compare aal member lists with a single direct archive operation.

The direct oracle uses short relative names so it also fits Windows argv limits.
The equivalent member list uses long paths and retains duplicate archive names.
"""

import argparse
import ast
import hashlib
import json
import os
from pathlib import Path
import shutil
import shlex
import subprocess
import tempfile


ROOT = Path(__file__).resolve().parents[2]


def sha(data):
    return hashlib.sha256(data).hexdigest()


def tool_path(value):
    path = Path(value).resolve()
    if not path.is_file() and path.with_suffix('.exe').is_file():
        path = path.with_suffix('.exe')
    if not path.is_file():
        found = shutil.which(value)
        if not found:
            raise RuntimeError('tool not found: ' + value)
        path = Path(found).resolve()
    return path


def run(argv, cwd, *, success=True, ackdir=None):
    env = os.environ | {'TMP': str(cwd), 'TMPDIR': str(cwd)}
    if ackdir is not None:
        env['ACKDIR'] = str(ackdir)
    result = subprocess.run([str(x) for x in argv], cwd=cwd, capture_output=True,
                            text=True, timeout=30, env=env)
    if success and result.returncode:
        raise RuntimeError('command failed: ' + repr(argv[:5]) + '\n'
                           + result.stdout + result.stderr)
    return result


def canonical_archive(path):
    data = bytearray(path.read_bytes())
    assert int.from_bytes(data[:2], 'little') == 0o177454, 'wrong archive magic'
    offset = 2
    members = []
    while offset < len(data):
        assert offset + 26 <= len(data), 'truncated header'
        name = bytes(data[offset:offset + 14]).rstrip(b'\0').decode('ascii')
        size = (int.from_bytes(data[offset + 22:offset + 24], 'little') << 16
                | int.from_bytes(data[offset + 24:offset + 26], 'little'))
        assert offset + 26 + size <= len(data), 'truncated member'
        payload = bytes(data[offset + 26:offset + 26 + size])
        members.append({'name': name, 'bytes': size, 'sha256': sha(payload)})
        # Only dates/ownership/modes are normalized. The symbol index and all
        # member positions, names, lengths and contents must remain identical.
        data[offset + 14:offset + 22] = b'\0' * 6 + (0o644).to_bytes(2, 'little')
        offset += 26 + size
        if offset < len(data):
            offset += size & 1
    assert offset == len(data), 'invalid padding'
    return bytes(data), members


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--ack', default='.obj/staging/bin/ack')
    parser.add_argument('--aal', default='.obj/staging/bin/aal')
    parser.add_argument('--platform', default='linux386')
    parser.add_argument('--runner', help='optional emulator executable for the linked artifacts')
    parser.add_argument('--receipt', type=Path, default=Path('.obj/aal-member-list.json'))
    args = parser.parse_args()
    ack, aal = tool_path(args.ack), tool_path(args.aal)
    runner = tool_path(args.runner) if args.runner else None
    (ROOT / '.obj').mkdir(exist_ok=True)
    receipt = {'schemaVersion': 1, 'platform': args.platform, 'status': 'running',
               'ackSha256': sha(ack.read_bytes()), 'aalSha256': sha(aal.read_bytes()),
               'controls': []}
    with tempfile.TemporaryDirectory(prefix='aal-list-', dir=ROOT / '.obj') as tmp:
        work = Path(tmp)
        sources = {'padding': 0, 'edgefirst': 1, 'edgelast': 2,
                   'truncleft': 3, 'truncright': 4, 'dupleft': 5, 'dupright': 6}
        for function, value in sources.items():
            source = work / (function + '.c')
            source.write_text('int ' + function + '(void) { return ' + str(value) + '; }\n')
            run([ack, '-m' + args.platform, '-c', '-o', function + '.o', source.name],
                work, ackdir=ack.parent.parent)
        directory = work / ('long-member-path-' + 'x' * 88)
        directory.mkdir()
        (directory / 'left').mkdir()
        (directory / 'right').mkdir()
        replacements = {0: ('first.o', 'edgefirst'), 10: ('abcdefghijklmn-one.o', 'truncleft'),
                        20: ('left/duplicate.o', 'dupleft'), 780: ('right/duplicate.o', 'dupright'),
                        790: ('abcdefghijklmn-two.o', 'truncright'), 810: ('last.o', 'edgelast')}
        short_names = []
        for i in range(811):
            name, function = replacements.get(i, ('m%04d.o' % i, 'padding'))
            shutil.copyfile(work / (function + '.o'), directory / name)
            short_names.append(name)
        long_names = [directory.name + '/' + name for name in short_names]
        long_argv_size = len(subprocess.list2cmdline([str(aal), 'qc', 'large.a', *long_names]))
        assert long_argv_size > 77999, 'fixture no longer exceeds the failed Windows command'
        direct = work / 'direct.a'
        response = work / 'response.a'
        run([aal, 'qc', direct, *short_names], directory)
        reference, reference_members = canonical_archive(direct)
        assert len(reference_members) == 812, 'expected symbol index plus 811 objects'
        assert sum(m['name'] == 'abcdefghijklmn' for m in reference_members) == 2
        assert sum(m['name'] == 'duplicate.o' for m in reference_members) == 2
        assert reference_members[1]['name'] == 'first.o' and reference_members[-1]['name'] == 'last.o'
        for name, separator, final_separator in [('lf', b'\n', True), ('crlf', b'\r\n', True),
                                                  ('unterminated', b'\n', False)]:
            member_list = work / (name + '.members')
            data = separator.join(n.encode() for n in long_names)
            member_list.write_bytes(data + (separator if final_separator else b''))
            response.unlink(missing_ok=True)
            run([aal, 'qcF', response.name, member_list.name], work)
            actual, members = canonical_archive(response)
            assert actual == reference and members == reference_members, name + ' archive differs'
            receipt['controls'].append({'name': name + '-811-members', 'status': 'passed',
                                        'listBytes': member_list.stat().st_size})
        receipt['largeArchive'] = {'memberCount': 811, 'unboundedCommandCharacters': long_argv_size,
            'memberListCommandCharacters': len(subprocess.list2cmdline([str(aal), 'qcF', response.name, 'lf.members'])),
            'canonicalSha256': sha(reference), 'canonicalBytes': len(reference),
            'symbolIndexSha256': reference_members[0]['sha256'],
            'duplicateNamesRetained': True, 'truncatedNameCollisionsRetained': True}
        # Reproduce the tempting Windows workaround as a negative control.
        # Separate q operations discard collisions in later batches.
        chunked = work / 'chunked.a'
        for offset in range(0, len(short_names), 64):
            run([aal, 'qc', chunked, *short_names[offset:offset + 64]], directory)
        chunked_bytes, chunked_members = canonical_archive(chunked)
        assert chunked_bytes != reference
        assert len(chunked_members) == len(reference_members) - 2
        assert sum(m['name'] == 'abcdefghijklmn' for m in chunked_members) == 1
        assert sum(m['name'] == 'duplicate.o' for m in chunked_members) == 1
        receipt['controls'].append({'name': '64-member-batching-negative-control',
            'status': 'different-as-required', 'lostMembers': 2,
            'canonicalSha256': sha(chunked_bytes)})
        # Paths are literal lines, including spaces and apostrophes.
        special = ["member one.o", "member's-two.o"]
        for name, function in zip(special, ('edgefirst', 'edgelast')):
            shutil.copyfile(work / (function + '.o'), work / name)
        run([aal, 'qc', 'special-direct.a', *special], work)
        (work / 'special.members').write_text('\n'.join(special) + '\n')
        run([aal, 'qcF', 'special-response.a', 'special.members'], work)
        assert canonical_archive(work / 'special-direct.a') == canonical_archive(work / 'special-response.a')
        receipt['controls'].append({'name': 'literal-spaces-and-apostrophe', 'status': 'passed'})
        # Exercise the actual generated library command twice. A complete-output
        # rebuild must replace an old member, rather than q silently keeping it.
        tree = ast.parse((ROOT / 'build/ack.py').read_text())
        toolchain = next(node for node in tree.body
                         if isinstance(node, ast.ClassDef) and node.name == 'AckToolchain')
        assignment = next(node for node in toolchain.body if isinstance(node, ast.Assign)
                          and any(isinstance(t, ast.Name) and t.id == 'AR' for t in node.targets))
        commands = ast.literal_eval(assignment.value)
        script = 'set -e\n'
        for command in commands:
            command = command.replace('$(INSDIR)/bin/aal', shlex.quote(aal.as_posix()))
            command = command.replace('$[outs[0]]', 'rebuilt.a').replace('$[outs]', 'rebuilt.a')
            command = command.replace('$[ins]', 'rebuild.o')
            assert '$[' not in command and '$(' not in command
            script += '( ' + command + ' )\n'
        (work / 'rebuild.sh').write_text(script, newline='\n')
        shell = tool_path('sh')
        for function in ('edgefirst', 'edgelast'):
            shutil.copyfile(work / (function + '.o'), work / 'rebuild.o')
            run([shell, 'rebuild.sh'], work)
        run([aal, 'qc', 'fresh.a', 'rebuild.o'], work)
        assert canonical_archive(work / 'rebuilt.a') == canonical_archive(work / 'fresh.a')
        receipt['controls'].append({'name': 'complete-library-rebuild-replaces-old-member',
                                    'status': 'passed'})
        # A malformed list must fail before modifying an existing archive.
        invalid = {'empty-list': b'', 'empty-entry': b'\n',
                   'embedded-empty-entry': b'edgefirst.o\n\nedgelast.o\n',
                   'nul-entry': b'edgefirst.o\0ignored\n',
                   'crlf-empty-entry': b'edgefirst.o\r\n\r\n'}
        for name, data in invalid.items():
            (work / 'invalid.members').write_bytes(data)
            before = response.read_bytes()
            result = run([aal, 'qcF', response.name, 'invalid.members'], work, success=False)
            assert result.returncode and response.read_bytes() == before, name + ' changed archive or succeeded'
            assert 'member list' in result.stderr.lower(), result.stderr
            receipt['controls'].append({'name': name, 'status': 'rejected-before-archive-change'})
        for name, operands in [('missing-list', ['absent.members']),
                               ('extra-list-operand', ['lf.members', 'extra.members'])]:
            before = response.read_bytes()
            result = run([aal, 'qcF', response.name, *operands], work, success=False)
            assert result.returncode and response.read_bytes() == before, name
            receipt['controls'].append({'name': name, 'status': 'rejected-before-archive-change'})
        # Preserve the existing nonfatal behavior for an unreadable member.
        missing = ['edgefirst.o', 'absent.o', 'edgelast.o']
        direct_missing = run([aal, 'qc', 'missing-direct.a', *missing], work, success=False)
        (work / 'missing.members').write_text('\n'.join(missing) + '\n')
        response_missing = run([aal, 'qcF', 'missing-response.a', 'missing.members'], work, success=False)
        assert direct_missing.returncode == response_missing.returncode
        assert direct_missing.stderr == response_missing.stderr
        assert canonical_archive(work / 'missing-direct.a') == canonical_archive(work / 'missing-response.a')
        receipt['controls'].append({'name': 'missing-member-legacy-parity', 'status': 'passed',
                                    'exitCode': response_missing.returncode})
        # Both archives must resolve symbols on both sides of the old command
        # limit, including each duplicate/truncated-name member, to the same program.
        used = [name for name in sources if name != 'padding']
        (work / 'main.c').write_text('#include <stdio.h>\n' +
            ''.join('int ' + name + '(void);\n' for name in used) +
            'int main(void) { if (' + '+'.join(name + '()' for name in used) +
            ' != 21) { puts("bad member selection"); return 1; }\n' +
            'puts("aal member list ok"); return 0; }\n')
        for name, library in [('direct-program', direct), ('response-program', response)]:
            run([ack, '-m' + args.platform, '-o', name, 'main.c', library],
                work, ackdir=ack.parent.parent)
        direct_program = (work / 'direct-program').read_bytes()
        assert direct_program == (work / 'response-program').read_bytes(), 'linked artifacts differ'
        receipt['controls'].append({'name': 'linked-symbol-selection', 'status': 'passed',
                                    'artifactSha256': sha(direct_program), 'bytes': len(direct_program)})
        receipt['execution'] = {'status': 'not-run'}
        if runner:
            results = []
            for name in ('direct-program', 'response-program'):
                result = run([runner, work / name], work)
                assert result.stdout.replace('\r\n', '\n') == 'aal member list ok\n'
                assert result.stderr == ''
                results.append({'artifact': name, 'exitCode': result.returncode,
                                'stdout': result.stdout, 'stderr': result.stderr})
            receipt['execution'] = {'status': 'passed', 'runnerSha256': sha(runner.read_bytes()),
                                    'cells': results}
        receipt['status'] = 'passed'
    args.receipt.parent.mkdir(parents=True, exist_ok=True)
    args.receipt.write_text(json.dumps(receipt, indent=2) + '\n')
    print(json.dumps(receipt, indent=2))


if __name__ == '__main__':
    main()
