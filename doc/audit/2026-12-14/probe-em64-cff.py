#!/usr/bin/env python3
"""Observe CFF width and optimization behavior. Keep raw core files out of reports."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

def digest(path):
    return sha256(path.read_bytes()).hexdigest()

def probe(staging, output):
    lib = staging.resolve() / "lib/ack"
    tool = {n:lib / n for n in ('em_encode', 'em_ass', 'em_opt', 'em_opt2', 'em_int', 'em_decode')}
    results = []
    for model in ('em22','em24','em44'):
        word, pointer = map(int, model[-2:])
        for name, sizes, bits, expected in (
                ('equal', [4, 4], 0x3f800000, 0x3f800000),
                ('widen-narrow', [4, 8, 4], 0x3f800000, 0x3f800000),
                ('negative-zero', [4, 8, 4], 0x80000000, 0x80000000),
                ('signalling-nan', [4, 8, 4], 0x7f800001, 0x7f800001),
                ('quiet-nan', [4, 8, 4], 0x7fc00001, 0x7fc00001),
                ('invalid-equal', [2, 2], 0x3f800000, 0x3f800000),
                ('invalid-pair', [4, 16, 4], 0x3f800000, 0x3f800000),
                ('aliased-widths', [3, 14], 0x3f800000, 0x3f800000)):
            def rom(label, n):
                return label + "\n rom " + ",".join("%dU1" % b for b in n.to_bytes(4,"little")) + "\n"
            src = (f" mes 2,{word},{pointer}\n exp $_m_a_i_n\n" + rom("value", bits)
                   + rom("expected", expected) + " pro $_m_a_i_n,0\n lae value\n loi 4\n"
                   + "".join(f" loc {a}\n loc {b}\n cff\n" for a,b in zip(sizes, sizes[1:]))
                   + " lae expected\n loi 4\n cms 4\n zne *1\n loc 0\n loc 1\n mon\n"
                   + "1\n loc 41\n loc 1\n mon\n end 0\n")
            with TemporaryDirectory() as tmp:
                root = Path(tmp)
                def run(name, *args, check=True):
                    return subprocess.run([tool[name], *args], cwd=root, timeout=30,
                                          capture_output=True, check=check)
                (root / "case.e").write_text(src)
                run("em_encode", "case.e", "case.k")
                for route in ("plain", "em_opt", "em_opt2"):
                    compact = root / "case.k"
                    if route != "plain":
                        compact = root / "case.m"
                        compact.write_bytes(run(route, "case.k").stdout)
                    decoded = run("em_decode", compact.name).stdout.decode().splitlines()
                    run("em_ass", "-sx", "-+t", "-o", "case.out", compact.name)
                    proc = run("em_int", "-n1000000", "case.out", check=False)
                    (root / "int.core").unlink(missing_ok=True)
                    if proc.returncode == 1 and b'Illegal instruction' in proc.stderr:
                        result = 'EILLINS'
                    elif proc.returncode in (0,41) and not proc.stderr:
                        result = 'same' if not proc.returncode else 'different'
                    else:
                        raise ValueError((name, model, route, proc))
                    results.append(dict(model=model, route=route, name=name, result=result,
                                        conversions=sum(line.strip() == 'cff' for line in decoded),
                                        sourceSha256=digest(root / 'case.e'), compactSha256=digest(compact),
                                        imageSha256=digest(root / 'case.out')))
    output.write_text(json.dumps({'tools':{k:digest(v) for k,v in tool.items()},
                                  'scriptSha256':digest(Path(__file__)), 'observations':results},indent=2)+'\n')
    for index in range(0,len(results),3):
        row=results[index:index+3]
        print(row[0]['model'],row[0]['name'],[(r['conversions'],r['result']) for r in row])

if __name__ == '__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--staging',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True)
    a=p.parse_args()
    probe(a.staging,a.output)
