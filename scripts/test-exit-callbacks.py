#!/usr/bin/env python3
"""Check real C atexit and Modula-2 epilogue behavior, including all 32 slots."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
ROOT=Path(__file__).resolve().parents[1]

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--cc',default='cc')
    p.add_argument('--output',type=Path,default=Path('.obj/exit-callbacks'))
    p.add_argument('--staging',type=Path)
    p.add_argument('--emu8051-run',type=Path)
    args=p.parse_args(); out=args.output.resolve(); out.mkdir(parents=True,exist_ok=True)
    sources={
        'c-exit.c':'lang/cem/libcc.ansi/sys/exit/exit.c',
        'c-atexit.c':'lang/cem/libcc.ansi/sys/exit/atexit.c',
        'atexits.h':'lang/cem/libcc.ansi/sys/exit/atexits.h',
        'm2-halt.c':'lang/m2/libm2/halt.c',
        'm2-epilogue.c':'lang/m2/libm2/epilogue.c',
        'host.c':'tests/runtime-diagnostics/callbacks.c',
    }
    identities={}
    for target,source in sources.items():
        data=(ROOT/source).read_bytes();(out/target).write_bytes(data)
        identities[source]=hashlib.sha256(data).hexdigest()
    (out/'libm2.h').write_text('/* OS exit is captured by the test. */\n')
    rows=[]
    for runtime in (1,2):
        command=[args.cc,'-std=c99','-O1','-g','-fno-builtin','-fsanitize=undefined',
                 '-fno-sanitize-recover=all',f'-DRUNTIME={runtime}','-I',str(out),
                 '-o',str(out/f'test-{runtime}'),str(out/'host.c')]
        compiled=subprocess.run(command,capture_output=True,text=True,timeout=60)
        row={'runtime':runtime,'compileCommand':command,'compileExitCode':compiled.returncode,
             'compileLog':compiled.stdout+compiled.stderr,'passed':False}
        if compiled.returncode==0:
            run=subprocess.run([str(out/f'test-{runtime}')],capture_output=True,text=True,timeout=10)
            row.update(exitCode=run.returncode,stdout=run.stdout,stderr=run.stderr,passed=run.returncode==0)
        rows.append(row);print(row.get('stdout',row['compileLog']),end='',flush=True)
    target_rows=[]
    if bool(args.staging) != bool(args.emu8051_run):
        p.error('--staging and --emu8051-run must be provided together')
    if args.staging:
        staging=args.staging.resolve(); runner=args.emu8051_run.resolve()
        fixture=ROOT/'tests/runtime-diagnostics/target-callbacks.c'
        identities[str(fixture.relative_to(ROOT))]=hashlib.sha256(fixture.read_bytes()).hexdigest()
        for target,part in [('stc89',2),('stc15w',3),('stc12',0)]:
            for runtime in (1,2):
                for case,want in [(0,b'\0'),(1,b'321\0'),(2,b'x'*32+b'\0'),(3,b'321\0')]:
                    for opt in (0,1):
                        directory=out/f'{target}-runtime{runtime}-case{case}-O{opt}'
                        directory.mkdir(exist_ok=True)
                        (directory/'main.c').write_bytes(fixture.read_bytes())
                        command=[str(staging/'bin/ack'),'-m'+target,'-O'+str(opt),
                            '-DKIND='+str(runtime),'-DCASE='+str(case),'-o','program.ihx','main.c']
                        if runtime==2: command.append('-lmodula2')
                        compiled=subprocess.run(command,cwd=directory,env=os.environ|{'ACKDIR':str(staging)},capture_output=True,timeout=60)
                        row={'target':target,'runtime':runtime,'case':case,'optimization':opt,
                            'compileCommand':command,'compileExitCode':compiled.returncode,
                            'compileLog':(compiled.stdout+compiled.stderr).decode(errors='replace'),'passed':False}
                        if compiled.returncode==0:
                            image=directory/'program.ihx'
                            row['artifactSha256']=hashlib.sha256(image.read_bytes()).hexdigest()
                            runcommand=[str(runner),'-p',str(part),'-n','100000000',str(image)]
                            run=subprocess.run(runcommand,input=b'',capture_output=True,timeout=30)
                            row.update(runCommand=runcommand,exitCode=run.returncode,stdoutHex=run.stdout.hex(),
                                expectedHex=want.hex(),stderr=run.stderr.decode(errors='replace'),
                                passed=run.returncode==0 and run.stdout==want)
                        target_rows.append(row)
                        print(target,runtime,case,opt,'passed' if row['passed'] else 'FAILED',flush=True)
    report={'targets':target_rows,'sources':identities,'cases':rows,'passed':all(r['passed'] for r in rows+target_rows)}
    (out/'qualification.json').write_text(json.dumps(report,indent=2)+'\n')
    return 0 if report['passed'] else 1
if __name__=='__main__': raise SystemExit(main())
