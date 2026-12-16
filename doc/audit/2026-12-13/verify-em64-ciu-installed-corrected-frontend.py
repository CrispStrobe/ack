import argparse, hashlib, json, os, subprocess
from pathlib import Path
p=argparse.ArgumentParser()
p.add_argument('--sdk',required=True,type=Path)
p.add_argument('--interpreter',required=True,type=Path)
p.add_argument('--output',required=True,type=Path)
a=p.parse_args()
a.sdk=a.sdk.resolve(); a.interpreter=a.interpreter.resolve(); a.output=a.output.resolve()
a.output.mkdir(parents=True,exist_ok=False)
source='''volatile int value = -1;
unsigned long widen_signed(int input) { return input; }
int main(void) { unsigned long result = widen_signed(value); unsigned char *p = (unsigned char *)&result; return p[0] == 255 && p[1] == 255 && p[2] == 255 && p[3] == 255 ? 0 : 41; }
'''
sha=lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
env=dict(os.environ,ACKDIR=str(a.sdk),TMPDIR=str(a.output),UBSAN_OPTIONS='halt_on_error=1:print_stacktrace=1')
r={'status':'running','scope':'Actual installed C frontend and optimizer compile unchanged narrow C conversions at O0/O1; independently selected interpreter executes the linked images. Not a complete SDK release qualification.','sdkSource':json.loads((a.sdk/'SOURCE.json').read_text()) if (a.sdk/'SOURCE.json').exists() else None,'tools':{str(x):sha(x) for x in [a.sdk/'bin/ack',a.sdk/'lib/ack/em_cemcom.ansi',a.sdk/'lib/ack/em_opt',a.interpreter]},'checks':[]}
try:
    for model in ('em22','em24','em44'):
        for opt in ('O0','O1'):
            for negative in (False,True):
                name=f'{model}-{opt}'+('-wrong-expectation' if negative else '')
                s=a.output/(name+'.c'); image=a.output/(name+'.out')
                s.write_text(source.replace('p[0] == 255','p[0] == 254') if negative else source)
                cmd=[str(a.sdk/'bin/ack'),'-m'+model,'-'+opt,'-o',str(image),str(s)]
                c=subprocess.run(cmd,cwd=a.output,env=env,capture_output=True,timeout=60)
                item={'name':name,'compileCommand':cmd,'compileStatus':c.returncode,'compileStdout':c.stdout.decode(),'compileStderr':c.stderr.decode(),'sourceSha256':sha(s)}
                assert c.returncode==0 and not c.stdout and not c.stderr,item
                cmd=[str(a.interpreter),'-n1000000',str(image)]
                x=subprocess.run(cmd,cwd=a.output,env=env,capture_output=True,timeout=30)
                item.update(runCommand=cmd,status=x.returncode,expectStatus=41 if negative else 0,stdoutHex=x.stdout.hex(),stderr=x.stderr.decode(),imageSha256=sha(image))
                item['pass']=x.returncode==item['expectStatus'] and not x.stdout and not x.stderr
                r['checks'].append(item)
                assert item['pass'],item
    r['status']='passed'
finally:
    # Unexpected native fatal traps can copy host environment bytes to a core.
    # Preserve diagnostics and hashes only, including when a control fails.
    (a.output/'int.core').unlink(missing_ok=True)
    (a.output/'qualification.json').write_text(json.dumps(r,indent=2)+'\n')
print(f"{r['status']}: {len(r['checks'])} C frontend controls")
