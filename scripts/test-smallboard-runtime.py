#!/usr/bin/env python3
"""Compile and execute constrained integer profiles on the selected STC parts.

Each ordinary arithmetic/array case has a deliberately false check. Success is
an exact zero exit-status byte from the platform; failure must run the language
trap/error path and emit its independent expected diagnostic and exit byte.
This does not qualify general console libraries or arbitrary RAM/stack budgets.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
CASES = [
    ('c', 'c-arithmetic.c', '== 91', '== 90', 1, b''),
    ('c', 'c-arrays.c', '== 55', '== 54', 1, b''),
    ('pascal', 'pascal-arithmetic.p', '= 91', '= 90', 68, b''),
    ('pascal', 'pascal-arrays.p', '= 55', '= 54', 68, b''),
    ('modula2', 'modula2-arithmetic.mod', '#91', '#90', 123, b''),
    ('modula2', 'modula2-arrays.mod', '#55', '#54', 125, b''),
    ('basic', 'basic-arithmetic.bas', '<>385', '<>384', 3, b''),
    ('basic', 'basic-branches.bas', '<>4 THEN', '<>5 THEN', 5, b''),
    ('basic', 'basic-onerror.bas', 'ERR<>3', 'ERR<>4', 5, b'LINE 0:ERROR 3\n'),
]

def sha(data):
    return hashlib.sha256(data).hexdigest()

def image_bytes(path):
    image=bytearray(); ended=False
    for line in path.read_text().splitlines():
        if not line.startswith(':'): raise ValueError('not Intel HEX')
        record=bytes.fromhex(line[1:])
        if len(record)!=record[0]+5 or sum(record)%256: raise ValueError('bad Intel HEX checksum/size')
        if record[3]==1:
            if record!=bytes.fromhex('00000001ff'): raise ValueError('bad EOF')
            ended=True
        elif record[3]==0 and not ended:
            address=int.from_bytes(record[1:3],'big')
            if address!=len(image): raise ValueError('noncontiguous output image')
            image.extend(record[4:-1])
        else: raise ValueError('unexpected Intel HEX record')
    if not ended: raise ValueError('missing Intel HEX EOF')
    return bytes(image)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--staging',type=Path,required=True)
    parser.add_argument('--emu8051-run',type=Path,required=True)
    parser.add_argument('--output',type=Path,default=Path('.obj/smallboard-runtime'))
    args=parser.parse_args()
    staging=args.staging.resolve(); runner=args.emu8051_run.resolve()
    output=args.output.resolve(); output.mkdir(parents=True,exist_ok=True)
    report={'scope':'Named self-checking integer fixtures, native compiler and CPU emulator; no physical-board claim',
        'sourceRevision':subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),
        'runnerSha256':sha(runner.read_bytes()),'compilerSha256':sha((staging/'bin/ack').read_bytes()),
        'harnessSha256':sha(Path(__file__).read_bytes()),'cases':[]}
    for target,part,limit,languages in [('stc12',0,61440,('modula2','basic')),
            ('stc15',1,61440,('basic',)),
            ('stc89',2,8192,None),('stc15w',3,8185,None)]:
        for language,filename,original,replacement,trap,prefix in CASES:
            if languages is not None and language not in languages:
                continue
            source=(ROOT/'tests/smallboard-runtime'/filename).read_text()
            if source.count(original)!=1: raise ValueError('negative-control replacement is not unique')
            for negative in (False,True):
                content=source.replace(original,replacement) if negative else source
                for optimization in (0,1):
                    name=f'{target}-{Path(filename).stem}-negative{int(negative)}-O{optimization}'
                    directory=output/name; directory.mkdir(exist_ok=True)
                    entry='main'+Path(filename).suffix
                    (directory/entry).write_text(content)
                    image=directory/'program.ihx'; image.unlink(missing_ok=True)
                    command=[str(staging/'bin/ack'),'-m'+target,'-O'+str(optimization),
                        '-o',image.name,entry]
                    result=subprocess.run(command,cwd=directory,env=os.environ|{'ACKDIR':str(staging)},capture_output=True,timeout=60)
                    row={'target':target,'language':language,'fixture':filename,'negativeControl':negative,
                        'optimization':optimization,'sourceSha256':sha(content.encode()),
                        'sourcePath':str((directory/entry).relative_to(output)),
                        'compileCommand':command,'compileExitCode':result.returncode,
                        'compileStdout':result.stdout.decode(errors='replace'),
                        'compileStderr':result.stderr.decode(errors='replace'),'passed':False}
                    if result.returncode==0:
                        decoded=image_bytes(image)
                        row.update(imageBytes=len(decoded),limitBytes=limit,artifactSha256=sha(image.read_bytes()))
                        command=[str(runner),'-p',str(part),'-n','100000000',str(image)]
                        result=subprocess.run(command,input=b'',capture_output=True,timeout=30)
                        if negative:
                            if language == 'c':
                                diagnostic = bytes([trap])
                            elif language == 'basic':
                                diagnostic = f'LINE 0:ERROR {trap}\n'.encode() + b'\xff'
                            else:
                                diagnostic = f': error number {trap}\n'.encode() + bytes([trap+1])
                            expected=prefix+diagnostic
                        else:
                            expected=prefix+b'\0' 
                        row.update(runCommand=command,exitCode=result.returncode,stdoutHex=result.stdout.hex(),
                            expectedHex=expected.hex(),runStderr=result.stderr.decode(errors='replace'),
                            passed=result.returncode==0 and result.stdout==expected and result.stderr==b'' and len(decoded)<=limit)
                    report['cases'].append(row)
                    print(name,'passed' if row['passed'] else 'FAILED',flush=True)
                    if not row['passed']: print(json.dumps(row),flush=True)
                    (output/'qualification.json').write_text(json.dumps(report,indent=2)+'\n')
    report['passed']=all(row['passed'] for row in report['cases'])
    (output/'qualification.json').write_text(json.dumps(report,indent=2)+'\n')
    return 0 if report['passed'] else 1

if __name__=='__main__': raise SystemExit(main())
