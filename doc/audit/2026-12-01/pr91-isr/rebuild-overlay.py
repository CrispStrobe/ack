import os,subprocess,shutil,json,hashlib
from pathlib import Path
root=Path('/workspace/scratch/5e29bb882a7d/ack-isr')
work=Path('/workspace/scratch/5e29bb882a7d/pr91-review')
base=Path('/workspace/scratch/5e29bb882a7d/ci-evidence/native-1c7f7ddd/ack')
stage=work/'merged-runtime-overlay'
if not stage.exists():shutil.copytree(base,stage,copy_function=os.link)
ack=stage/'bin/ack';aal=stage/'bin/aal';env=os.environ|{'ACKDIR':str(stage)}
log=[]
def run(cmd,cwd=root):
 c=subprocess.run([str(x) for x in cmd],cwd=cwd,env=env,capture_output=True,timeout=60)
 log.append({'command':[str(x) for x in cmd],'cwd':str(cwd),'exitCode':c.returncode,'stdout':c.stdout.decode(errors='replace'),'stderr':c.stderr.decode(errors='replace')})
 (work/'overlay-build.json').write_text(json.dumps(log,indent=2)+'\n')
 if c.returncode:raise RuntimeError(c.stderr.decode(errors='replace'))
 return c.stdout
for p in ('stc12','stc15','stc89','stc15w','mcs51'):
 out=work/'overlay-objects'/p;out.mkdir(parents=True,exist_ok=True)
 for dest,src in [(stage/'share/ack/descr'/p,root/'plat'/p/'descr'),(stage/'share/ack'/p/'include/ack/plat.h',root/'plat'/p/'include/ack/plat.h')]:
  dest.unlink(missing_ok=True);shutil.copy2(src,dest)
 boot=stage/'share/ack'/p/'boot.o';boot.unlink(missing_ok=True)
 run([ack,'-m'+p,'-c','-o',boot,root/'plat'/p/'boot.s'])
 for name in ('libem.a','libpascal.a'):
  path=stage/'share/ack'/p/name;data=path.read_bytes();path.unlink();path.write_bytes(data)
 count=int(run(['python3',root/'mach/i51/libem/split.py','--count',root/'mach/i51/libem/frame.s']))
 run(['python3',root/'mach/i51/libem/split.py',root/'mach/i51/libem/frame.s',str(out/'frame_'),count])
 frame_objects=[]
 for src in sorted(out.glob('frame_*.s')):
  dst=src.with_suffix('.o');run([ack,'-m'+p,'-O','-I'+str(root/'mach/i51/libem'),'-c','-o',dst,src]);frame_objects.append(dst)
 run([aal,'r',stage/'share/ack'/p/'libem.a',*frame_objects])
 pc_objects=[]
 for src in sorted((root/'lang/pc/libpc').glob('*.c')):
  dst=out/(src.stem+'.o');run([ack,'-m'+p,'-O','-I'+str(root/'lang/pc/include'),'-I'+str(root/'h'),'-c','-o',dst,src]);pc_objects.append(dst)
 run([aal,'r',stage/'share/ack'/p/'libpascal.a',*pc_objects])
 print(p,'rebuilt',len(frame_objects),'frame objects and',len(pc_objects),'Pascal objects',flush=True)
print('stage',stage)
