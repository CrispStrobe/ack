#!/usr/bin/env python3
"""Reproduce ordinary AVR converter failures against an existing ACK SDK."""
import argparse
import hashlib
import json
from pathlib import Path
import resource
import runpy
import signal
import struct
import subprocess

p=argparse.ArgumentParser(description=__doc__)
p.add_argument('--repo', type=Path, required=True)
p.add_argument('--predecessor', type=Path, required=True)
p.add_argument('--work', type=Path, required=True)
a=p.parse_args()
root, prior, work=a.repo.resolve(),a.predecessor.resolve(),a.work.resolve()
work.mkdir(exist_ok=True)
t=runpy.run_path(str(root/'scripts/test-aihexlod.py'))
current=work/'fixed-ubsan'
def sha(data): return hashlib.sha256(data).hexdigest()
source=subprocess.check_output(['git','show','8c6877fa9f18d45a00254d51efcd2d051f195ddc:util/amisc/aihexlod.c'],cwd=root)
(work/'predecessor.c').write_bytes(source)
subprocess.run(['gcc','-std=c11','-O1','-g','-fsanitize=address,undefined','-fno-sanitize-recover=all','-I'+str(root/'h'),str(work/'predecessor.c'),'-o',str(work/'predecessor-asan')],check=True)
subprocess.run(['gcc','-std=c11','-O2','-Wall','-Wextra','-Werror','-fsanitize=undefined','-fno-sanitize-recover=all','-I'+str(root/'h'),str(root/'util/amisc/aihexlod.c'),'-o',str(current)],check=True)
report={'predecessor_source_revision':'8c6877fa9f18d45a00254d51efcd2d051f195ddc',
        'before_source_sha256':sha(source),'after_source_sha256':sha((root/'util/amisc/aihexlod.c').read_bytes()),
        'header_sha256':sha((root/'h/out.h').read_bytes()),
        'regression_sha256':sha((root/'scripts/test-aihexlod.py').read_bytes()),
        'predecessor_binary_sha256':sha(prior.read_bytes()),'fixed_binary_sha256':sha(current.read_bytes()),
        'evidence_script_sha256':sha(Path(__file__).read_bytes()),'cases':{}}
for count in (66,65535):
    data=t['ack_object']([(0,b'\x0c\x94\x00\x00')],names=count)
    # Independently validate the symbol count, each unique name offset and
    # terminator, full table extent, and distinct external definitions.
    header=struct.unpack_from('<6H2I',data)
    assert header[5]==count and header[6]==4 and header[7]==count*6
    symbols_at=20+20+header[6]
    strings_at=symbols_at+count*12
    assert len(data)==strings_at+header[7]
    names=set()
    for i in range(count):
        offset,kind,desc,value=struct.unpack_from('<IHHI',data,symbols_at+i*12)
        assert kind==0x81 and desc==0 and value==i and strings_at<=offset<len(data)
        end=data.index(b'\0',offset)
        name=data[offset:end]
        assert name==f's{i:04x}'.encode() and name not in names
        names.add(name)
    (work/'input.out').write_bytes(data)
    outputs={}
    for name,binary in [('original_sdk',prior),('original_asan',work/'predecessor-asan'),('fixed_ubsan',current)]:
        output=work/(name+'.hex')
        output.write_bytes(t['UNCHANGED'])
        result=subprocess.run([str(binary),'-o',str(output),str(work/'input.out')],capture_output=True,timeout=30)
        contents=output.read_bytes() if output.exists() else None
        (work/(name+f'-symbols-{count}.stderr')).write_bytes(result.stderr)
        outputs[name]={'returncode':result.returncode,'stderr_sha256':sha(result.stderr),
                       'stderr_excerpt':result.stderr.decode(errors='replace')[:300],
                       'output_size':None if contents is None else len(contents),
                       'output_sha256':None if contents is None else sha(contents),
                       'matches_oracle':contents==t['hex_bytes']([(0,b'\x0c\x94\x00\x00')])}
    assert outputs['original_sdk']['returncode']!=0
    assert outputs['original_asan']['returncode']!=0
    assert outputs['fixed_ubsan']['matches_oracle'] and outputs['fixed_ubsan']['returncode']==0
    report['cases']['symbols-'+str(count)]={'input_size':len(data),'input_sha256':sha(data),'unique_names_validated':len(names),'tools':outputs}
(work/'input.out').write_bytes(t['ack_object']([(0,b'FLASH')]))
outputs={}
for name,binary in [('original_sdk',prior),('fixed_ubsan',current)]:
    with open('/dev/full','wb') as sink:
        result=subprocess.run([str(binary),str(work/'input.out')],stdout=sink,stderr=subprocess.PIPE,timeout=30)
    outputs[name]={'returncode':result.returncode,'stderr':result.stderr.decode()}
assert outputs['original_sdk']['returncode']==0
assert outputs['fixed_ubsan']=={'returncode':1,'stderr':'aihexlod: write error\n'}
report['cases']['buffered-stdout-failure']=outputs
# Set a genuine, per-child 1-byte file-size limit; ignore SIGXFSZ so stdio
# reports its write error. This touches only the generated temporary file.
def one_byte_limit():
    signal.signal(signal.SIGXFSZ,signal.SIG_IGN)
    resource.setrlimit(resource.RLIMIT_FSIZE,(1,1))
outputs={}
for name,binary in [('original_sdk',prior),('fixed_ubsan',current)]:
    output=work/(name+'.hex')
    output.write_bytes(t['UNCHANGED'])
    result=subprocess.run([str(binary),'-o',str(output),str(work/'input.out')],capture_output=True,timeout=30,preexec_fn=one_byte_limit)
    outputs[name]={'returncode':result.returncode,'stderr':result.stderr.decode(),'removed':not output.exists(),'output_size':output.stat().st_size if output.exists() else None}
assert outputs['original_sdk']['returncode']==0 and not outputs['original_sdk']['removed']
assert outputs['fixed_ubsan']['returncode']==1 and outputs['fixed_ubsan']['removed']
report['cases']['buffered-named-output-failure']=outputs
for label,data in [('bad-magic',t['ack_object']([(0,b'A')],magic=0)),('short-header',b''),('oversized-flash',t['ack_object']([(0,bytes(32769))])),('oversized-second-flash',t['ack_object']([(0,b'FIRST'),(0,bytes(32769))])),('short-flash',t['ack_object']([(0,b'A')])[:-1]),('short-after-record',t['ack_object']([(0,b'A'*17)])[:-1])]:
    (work/'input.out').write_bytes(data)
    outputs={}
    for name,binary in [('original_sdk',prior),('fixed_ubsan',current)]:
        output=work/(name+'.hex')
        output.write_bytes(t['UNCHANGED'])
        result=subprocess.run([str(binary),'-o',str(output),str(work/'input.out')],capture_output=True,timeout=30)
        contents=output.read_bytes() if output.exists() else None
        outputs[name]={'returncode':result.returncode,'stderr':result.stderr.decode(),'output_size':None if contents is None else len(contents),'preserved':contents==t['UNCHANGED'],'removed':contents is None}
        assert result.returncode==1
    assert outputs['original_sdk']!=outputs['fixed_ubsan']
    report['cases'][label]={'input_size':len(data),'input_sha256':sha(data),'tools':outputs}
(work/'before-after.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({'cases':len(report['cases']),'symbol_counts':{k:v['tools']['original_sdk']['returncode'] for k,v in report['cases'].items() if k.startswith('symbols-')},'report':str(work/'before-after.json')},indent=2))
