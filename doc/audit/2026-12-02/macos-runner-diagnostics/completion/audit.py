#!/usr/bin/env python3
"""Replay retained macOS evidence without executing the original native tools.

Run with --repo pointing to an ACK checkout containing commit 8ae423cd.
Only files next to this script are written. Archive bytes are retained exactly;
em.zip may instead be stored losslessly as em.zip.xz.
"""
import argparse
import ast
import hashlib
import io
import itertools
import json
import lzma
from pathlib import Path
import re
import struct
import subprocess
import zipfile

BASE = Path(__file__).resolve().parent
HEAD = '8ae423cd8371c491ec2c30a438981b75627638c7'
CHECKOUT = '79ccac4a33e9cb6af72667d0df1b06e34f285632'
TREE = '85575a2e7007e6f088d93a0b6088f4af0f31c65c'
ARTIFACTS = {
    'optimizer': (15573778013, 8958, '914910d48ffe8d9276edc6055d55a3ee9378dc49c1f6e074bb6e0b31bf4a0b54'),
    'em': (15573698144, 1133811, 'c7709a97f15d54a13f19697460d6c3f55b56217e29f02e822bcdf7ddb33a0f28'),
    'mips': (15572188858, 49445, '9d6c833c2bd171de5a7cd0f96952151a8541269f5a39559b09bb992299e72ea5'),
}

def sha(b):
    return hashlib.sha256(b).hexdigest()

def canonical(v):
    return json.dumps(v, sort_keys=True, separators=(',', ':')).encode()

def check(ok, label):
    if not ok:
        raise AssertionError(label)

def literal_constants(data):
    values = {}
    def value(n):
        if isinstance(n, ast.Name):
            return values[n.id]
        if isinstance(n, ast.BinOp) and isinstance(n.op, ast.Add):
            return value(n.left) + value(n.right)
        if isinstance(n, (ast.List, ast.Tuple)):
            v = [value(x) for x in n.elts]
            return tuple(v) if isinstance(n, ast.Tuple) else v
        if isinstance(n, ast.Dict):
            return {value(k): value(v) for k, v in zip(n.keys, n.values)}
        return ast.literal_eval(n)
    for n in ast.parse(data).body:
        if isinstance(n, ast.Assign) and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name):
            try:
                values[n.targets[0].id] = value(n.value)
            except (ValueError, KeyError, TypeError):
                pass
    return values

def em_filename(token):
    b = ast.literal_eval('b' + token.decode('ascii'))
    check(isinstance(b, bytes) and b.endswith(b'\0') and b'\0' not in b[:-1], 'EM filename')
    return b[:-1].decode()

SOURCE_RE = re.compile(rb" mes 4,(-?\d+),('(?:[^'\\]|\\.)*')")
DEBUG_RE = re.compile(rb" mes 13,('(?:[^'\\]|\\.)*'),(100|132),0")

def source_record(decoded):
    lines = decoded.replace(b'\r\n', b'\n').splitlines()
    records = [(i, SOURCE_RE.fullmatch(line)) for i, line in enumerate(lines) if line.startswith(b' mes 4,')]
    check(len(records) == 1 and records[0][0] == len(lines)-1 and records[0][1], 'one final source record')
    m = records[0][1]
    return {'file': em_filename(m[2]), 'lines': int(m[1])}, lines

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', type=Path, required=True)
    args = parser.parse_args()
    def git(*argv):
        return subprocess.check_output(['git', '-C', str(args.repo), *argv])
    def source(path):
        return git('show', HEAD + ':' + path)
    check(git('show', '-s', '--format=%T', HEAD).decode().strip() == TREE, 'pinned source tree')
    prospective = json.loads((BASE/'prospective-commit-raw.json').read_text())
    check(prospective['sha'] == CHECKOUT and prospective['tree']['sha'] == TREE, 'historical checkout tree')
    check([p['sha'] for p in prospective['parents']] == ['4f6925d70e1187ccf41854b47d5e1eeec1be00af', HEAD], 'historical parents')
    metadata = {a['id']: a for a in json.loads((BASE/'artifact-metadata.json').read_text())}
    archives, artifact_summary = {}, []
    for name, (ident, size, digest) in ARTIFACTS.items():
        path = BASE/(name+'.zip')
        data = path.read_bytes() if path.exists() else lzma.decompress((BASE/(name+'.zip.xz')).read_bytes())
        m = metadata[ident]
        check(len(data) == size == m['size_in_bytes'] and sha(data) == digest == m['digest'].removeprefix('sha256:'), name+' ZIP identity')
        check(m['workflow_run']['head_sha'] == HEAD and m['workflow_run']['id'] == 46758560055 and m['name'].endswith(CHECKOUT), name+' API provenance')
        z = zipfile.ZipFile(io.BytesIO(data))
        check(z.testzip() is None and len(z.namelist()) == len(set(z.namelist())), name+' ZIP CRC/names')
        archives[name] = {n: z.read(n) for n in z.namelist()}
        artifact_summary.append({'name': name, 'id': ident, 'zipBytes': size, 'zipSha256': digest, 'entries': len(z.namelist()), 'crcPassed': True})
    opt, em, mips = (archives[k] for k in ('optimizer', 'em', 'mips'))
    op = json.loads(opt['qualification.json']); mp = json.loads(mips['qualification.json'])
    cp = json.loads(em['source/qualification.json']); ap = json.loads(em['a68-source/qualification.json']); pp = json.loads(em['padding/summary.json'])
    check(all(r['status'] == 'passed' for r in (op, cp, ap, pp)) and mp['passed'], 'receipt status')
    check(mp['sourceRevision'] == CHECKOUT and mp['sourceTree'] == TREE and not mp['sourceDirty'], 'MIPS source identity')
    for r in (op, cp, ap):
        check(r['sourceCheckout']['revision'] == CHECKOUT and not r['sourceCheckout']['dirty'] and not r['sourceCheckout']['changedPaths'], 'clean checkout identity')

    # Reconstruct the source inventory from Git object bytes, not the receipt hash.
    entries = []
    for line in git('ls-tree', '-r', '-z', HEAD).split(b'\0'):
        if line:
            meta, path = line.split(b'\t', 1); mode, typ, oid = meta.decode().split()
            check(typ == 'blob', 'Git blob leaf'); entries.append((path.decode(), mode, oid))
    batch = subprocess.Popen(['git', '-C', str(args.repo), 'cat-file', '--batch'], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    files = []; symlinks = []
    for path, mode, oid in sorted(entries):
        batch.stdin.write((oid+'\n').encode()); batch.stdin.flush()
        hdr = batch.stdout.readline().decode().split(); check(hdr[:2] == [oid, 'blob'], 'Git batch header')
        data = batch.stdout.read(int(hdr[2])); check(batch.stdout.read(1) == b'\n', 'Git batch separator')
        if mode == '120000':
            symlinks.append(path)
            files.append({'path': path, 'mode': 0o755, 'type': 'symlink', 'target': data.decode()})
        else:
            check(mode in ('100644', '100755'), 'Git regular file mode')
            files.append({'path': path, 'mode': int(mode[-3:], 8), 'type': 'file', 'bytes': len(data), 'sha256': sha(data)})
    batch.stdin.close(); check(batch.wait() == 0, 'Git batch exit')
    inventory_sha = sha(canonical(files))
    for path in ('source/source-inventory.json', 'a68-source/source-inventory.json'):
        inv = json.loads(em[path])
        check(inv['files'] == files and inv['sha256'] == inventory_sha and inv['revision'] == CHECKOUT and not inv['dirty'], path+' Git inventory')
    check(len(files) == 9132 and len(symlinks) == 8, 'inventory expected membership')
    check(all(r['sourceCheckout']['sha256'] == inventory_sha for r in (op,cp,ap)), 'all source inventory digests')
    linux_files = [dict(f, mode=0o777) if f['type']=='symlink' else f for f in files]
    linux_sha = sha(canonical(linux_files))
    check(linux_sha == '2604b3ed14bef760b7b7561f1de47368bac05bf643a04bffdb066a2a40e83f28', 'Linux inventory relation')

    rehashed_refs = 0
    def artifact(a, collection, prefix=''):
        nonlocal rehashed_refs
        b = collection[prefix+a['path']]
        check(len(b) == a['bytes'] and sha(b) == a['sha256'], prefix+a['path']+' retained digest')
        rehashed_refs += 1
        return b
    def commands(rows, collection, prefix=''):
        for r in rows:
            check(r['exitCode'] == 0 and not r.get('timedOut', False), 'recorded command exit')
            for key in ('stdout', 'stderr', 'archive'):
                if key in r and isinstance(r[key], dict): artifact(r[key], collection, prefix)

    # Optimizer ordinary/library parity and independent binary-corruption controls.
    constants = literal_constants(source('scripts/test-em-opt-binary.py'))
    check(opt['input.e'] == constants['SOURCE'].encode() and sha(opt['input.e']) == op['fixtureSha256'], 'optimizer fixture')
    payload = b'ACK\0\x0a\x0d\x1a\x0d\x0a\xffEND\0'; header=bytes((173,0,159,122,122,122,255))
    symbols=(bytes((244,127))+b'payload',bytes((249,125))+b'probe')
    exports=[bytes((159,128))+a+b+b'\xff' for a,b in (symbols, symbols[::-1])]
    artifact(op['encodedFixture'], opt)
    check(op['payloadHex']==payload.hex() and len(op['cells'])==4 and len(op['commands'])==29, 'optimizer membership')
    observed=set()
    for c in op['cells']:
        observed.add((Path(c['optimizer']).name,c['inputMode']))
        plain=artifact(c['ordinary'],opt); library=artifact(c['library'],opt)
        check(c['status']=='passed' and plain.startswith(header) and plain.count(payload)==library.count(payload)==1, 'optimizer payload/header')
        check(any(library.startswith(header+x) and header+library[len(header+x):]==plain for x in exports), 'optimizer export-only difference')
        for key in ('ordinary','library'):
            p=c[key]['path'];check(opt[p]==opt[p[:-2]+'.roundtrip.k'],'optimizer retained roundtrip')
    check(observed==set(itertools.product(('em_opt','em_opt2'),('filename','stdin'))), 'optimizer exact cells')
    for c in op['negativeControls']:
        b=artifact(c['artifact'],opt)
        expected=library.replace(b'\n',b'\r\n') if c['name']=='lf-to-crlf' else library.split(b'\x1a',1)[0]
        check(c['name'] in ('lf-to-crlf','sub-as-eof') and c['status']=='rejected-as-required' and b==expected and b.count(payload)!=1, 'optimizer negative bytes')
        p=c['artifact']['path'][:-2]+'.roundtrip.k'
        if p in opt:check(opt[p]!=library,'negative roundtrip differs')
    check({c['name'] for c in op['negativeControls']}=={'lf-to-crlf','sub-as-eof'}, 'negative membership')
    check(all(c['exitCode']==0 for c in op['commands'][:25]),'positive optimizer command exits')

    # Verify both fixture/mode membership and all generated MIPS output bytes.
    constants=literal_constants(source('scripts/test-mips-table-reproducibility.py'))
    check(sha(source('scripts/test-mips-table-reproducibility.py'))==mp['harnessSha256'], 'MIPS pinned harness')
    check(mips['generator.lua']==source('mach/mips/as/mktables.lua') and sha(mips['generator.lua'])==mp['generator']['sha256'], 'MIPS generator')
    check(mips['ordered-pairs.lua']==constants['WRAPPER'].encode() and sha(mips['ordered-pairs.lua'])==mp['wrapperSha256'], 'MIPS wrapper')
    check(set(mp['fixtures'])=={'small','mips32'} and mp['summary']=={'controls':12,'passed':12,'failed':0},'MIPS exact fixtures')
    for name,f in mp['fixtures'].items():
        data=mips[name+'/instructions.dat'];expected=constants['SMALL_INPUT'] if name=='small' else source('mach/mips/as/instructions.dat')
        check(data==expected and sha(data)==f['inputSha256'], 'MIPS input')
        words=set()
        for line in data.decode().splitlines():
            line=line.split('#',1)[0].strip()
            words.update([line[7:]] if line.startswith('%token ') else re.findall(r'"([^"\s]+)"',line))
        words=sorted(words);check(len(words)==f['keywordCount'],'MIPS keywords')
        check({c['mode'] for c in f['cases']}==set(constants['MODES']) and len(f['cases'])==6,'MIPS modes')
        reference=None
        for c in f['cases']:
            prefix=name+'/'+c['mode']+'/'
            check(c['passed'] and c['exitCode']==0 and not c['errors'],'MIPS case result')
            outputs={n:mips[prefix+n] for n in constants['OUTPUTS']}
            for n,b in outputs.items():check(len(b)==c['files'][n]['bytes'] and sha(b)==c['files'][n]['sha256'],'MIPS output digest')
            if reference is None:reference=outputs
            check(outputs==reference,'MIPS repeatability')
            if name=='small':check(outputs==constants['SMALL_EXPECTED'],'MIPS independent small expectation')
            defs=re.findall(rb'^%token <y_word> OP_(\w+) /\* ([^ ]+) \*/$',outputs['definitions.y'],re.M)
            tokens=re.findall(rb'^0, OP_(\w+), 0, "([^"]+)",$',outputs['tokens.y'],re.M)
            check(defs==tokens and len(defs)==len(words) and {x[1] for x in defs}=={w.encode() for w in words} and len({x[0] for x in defs})==len(words),'MIPS keyword associations')
            check(set(re.findall(rb'\bOP_(\w+)\b',outputs['rules.y'])).issubset({x[0] for x in defs}),'MIPS rule symbols')
            for stream in ('stdout','stderr'):check(sha(mips[prefix+stream+'.log'])==c[stream+'Sha256'],'MIPS retained log')
            if not c['mode'].startswith('native'):
                traversal=words[::-1] if c['mode']=='descending' else words[1:]+words[:1] if c['mode']=='rotated' else words
                actual=[line.split('\t')[1:] for line in mips[prefix+'stderr.log'].decode().splitlines() if line.startswith('MIPS_PAIRS\t')]
                check(actual and all(x==traversal for x in actual) and len(actual)==c['controlledTraversals'] and sha('\n'.join(traversal).encode())==c['traversalSha256'],'controlled MIPS traversal')

    # Re-evaluate the 90 frontend cells and 36 physical-filename comparisons.
    constants=literal_constants(source('scripts/test-c-source-metadata.py')); fixtures=constants['FIXTURES'];obs={}
    expected_cells=set(itertools.product(fixtures,('22','24','44'),('no-lines','lines','debug'),range(2)))
    check(len(cp['cells'])==90 and cp['compilers'].keys()=={'candidate'},'source cells and compiler role')
    for c in cp['cells']:
        fixture,model,mode,index=c['id'].split('/'); key=(fixture,model,mode,int(index));check(key in expected_cells,'source membership');expected_cells.remove(key)
        text,logical,count,debugnames=fixtures[fixture]
        check(artifact(c['input'],em,'source/')==text.encode(),'source fixture bytes')
        compact=artifact(c['output'],em,'source/');decoded=artifact(c['decoded'],em,'source/');actual,lines=source_record(decoded)
        expected={'file':logical or c['input']['path'],'lines':count}
        check(actual==expected==c['actualSource']==c['expectedSource'] and c['passed'] and c['compileExitCode']==0 and not c['errors'],'source metadata')
        check(lines[0]==(' mes 2,'+model[0]+','+model[1]).encode(),'source model')
        final=lines[-1]+b'\n';pre='source/suffixes/'+sha(final)+'/'
        check(em[pre+'message.e']==b' mes 2,4,4\n'+final,'source suffix text')
        encoded=em[pre+'message.k'];check(encoded.startswith(bytes((173,0,159,122,124,124,255))),'source suffix header')
        suffix=encoded[7:];check(suffix and compact.endswith(suffix) and sha(compact[:-len(suffix)])==c['prefixSha256'],'source compact suffix')
        debug=[(em_filename(m[1]),int(m[2])) for line in lines if (m:=DEBUG_RE.fullmatch(line))]
        expected_debug=[(c['input']['path'],100)]+[(s,132) for s in debugnames] if mode=='debug' else []
        check(debug==expected_debug and c['debugFiles']==[list(x) for x in debug],'source debug contract')
        check(any(line.startswith(b' fil ') for line in lines)==(mode!='no-lines'),'source line contract')
        obs[key]=(compact,lines[:-1],actual)
    check(not expected_cells,'all source cells present')
    compare_count=0
    for fixture,(_,logical,_,_) in fixtures.items():
        if not logical:continue
        for model,mode in itertools.product(('22','24','44'),('no-lines','lines','debug')):
            a,b=(obs[(fixture,model,mode,i)] for i in range(2))
            if mode=='debug':
                normalized=[]
                for row in (a,b):normalized.append([line for line in row[1] if not ((m:=DEBUG_RE.fullmatch(line)) and m[2]==b'100')])
                check(normalized[0]==normalized[1] and a[2]==b[2],'physical source debug comparison')
            else:check(a[0]==b[0],'physical source byte comparison')
            compare_count+=1
    check(compare_count==36 and len(cp['comparisons'])==37 and all(c['passed'] for c in cp['comparisons']),'source comparison receipt')
    commands(cp['commands'],em,'source/');check(len(cp['commands'])==186,'source command count')

    # Algol member names come from the pinned runtime source list.
    mk=source('lang/a68s/liba68s/Makefile').decode().replace('\\\n',' ')
    names=re.search(r'^CFILES=(.*)$',mk,re.M)[1].split()+['ini.c']
    expected_algol={(model,Path(n).with_suffix('.o').name):n for model,n in itertools.product(('em24','em44'),names)}
    check(len(expected_algol)==42 and len(ap['cells'])==42 and sha(source('scripts/test-a68-library-metadata.py'))==ap['testSha256'],'Algol membership/harness')
    for c in ap['cells']:
        name=expected_algol.pop((c['model'],c['member']));sp='lang/a68s/liba68s/'+name;b=source(sp)
        check(c['source']=={'path':sp,'bytes':len(b),'sha256':sha(b)},'Algol pinned source')
        artifact(c['compact'],em,'a68-source/');actual,_=source_record(artifact(c['decoded'],em,'a68-source/'))
        listing=em['a68-source/'+c['model']+'/list.stdout'].decode().splitlines()
        check(listing.count(c['member'])==1 and actual['file']==sp==c['expectedSource']['file'] and actual==c['actualSource'] and c['passed'] and not c['errors'],'Algol logical member source')
    check(not expected_algol and not ap['errors'],'all Algol expected members')
    commands(ap['commands'],em,'a68-source/');check(len(ap['commands'])==86,'Algol command count')

    # Reconstruct documented archive bytes from literal fixtures. Mask only the
    # timestamp/ownership/mode offsets in the independently constructed layout.
    def member(name,data,symbol=''):return (name,data,symbol)
    def obj(name,symbol):
        strings=symbol.encode()+b'\0'
        return member(name,struct.pack('<6H2I',0x0202,0,0,0,0,1,0,len(strings))+struct.pack('<IHHI',32,0x81,0,0x1234)+strings,symbol)
    def archive(ms):
        sym=[m for m in ms if m[2]];strings=b''.join(m[2].encode()+b'\0' for m in sym);strings+=b'\0'*(len(strings)%2)
        index=struct.pack('<I',len(sym));position=2+(26+8+8*len(sym)+len(strings) if sym else 0);offset=0
        for _,data,symbol in ms:
            if symbol:index+=struct.pack('<II',offset,position);offset+=len(symbol)+1
            position+=26+len(data)+len(data)%2
        index+=struct.pack('<I',len(strings))+strings
        entries=([member('__.SYMDEF',index)] if sym else [])+ms;out=bytearray(struct.pack('<H',0o177454));headers=[];pads=[]
        for name,data,_ in entries:
            headers.append(len(out));out+=name.encode().ljust(14,b'\0')+b'\0'*8+struct.pack('<HH',len(data)>>16,len(data)&65535)+data
            if len(data)%2:pads.append(len(out));out+=b'\0'
        return bytes(out),headers,pads
    empty=member('empty.m',b'');odd=member('odd.m',b'abc');one=member('one.m',b'x');even=member('even.m',b'12');seed=member('seed.m',b'\xa5'*64)
    first=obj('first.o','firstnative');last=obj('last.o','last');indexed=[seed,first,odd,empty,last];short=[seed,empty,odd,one,even]
    boundaries=[member(n,bytes([v])*s) for n,s,v in [('n10240.m',10240,0x91),('n10239.m',10239,0x92),('even-block.m',10240,0x93),('n10241.m',10241,0x94),('n20481.m',20481,0x95),('n65537.m',65537,0x96)]]
    cases={'create-short':short,'create-member-list':short,'create-other-history':[member('seed.m',b'\x5a'*64),odd],'create-empty':[empty],'create-large-odd-alone':[member('large.m',b'\xc3'*10241)],'create-boundaries':boundaries,'append-legacy':[seed,odd,even],'replace-and-copy':[one,odd],'delete-to-odd-final':[seed,odd],'rewrite-final-padding':[seed,odd],'rewrite-unpadded-legacy':[seed,odd],'indexed-create':indexed,'indexed-member-list':indexed,'indexed-append':indexed,'indexed-replace':[seed,obj('first.o','replacement-long'),odd,empty,last],'indexed-delete':[seed,odd,empty,last]}
    check(len(pp['controls'])==18 and pp['passed']==18 and pp['failed']==0 and sha(source('tests/archiver/padding.py'))==pp['testSha256'],'padding scope')
    check({c['name'] for c in pp['controls']}==set(cases)|{'extract-without-padding','print-without-padding'},'padding exact membership')
    for c in pp['controls']:
        check(c['status']=='passed','padding receipt status')
        if c['name'] not in cases:continue
        expected,headers,pads=archive(cases[c['name']]);prefix='padding/'+c['name'];actual=em[prefix+'.actual.a'];normalized=bytearray(actual)
        for offset in headers:normalized[offset+14:offset+22]=b'\0'*8
        check(bytes(normalized)==expected==em[prefix+'.expected.a']==em[prefix+'.normalized.a'],'padding exact normalized bytes')
        check(sha(actual)==c['sha256'] and len(actual)==c['bytes']==c['expectedBytes'] and sha(expected)==c['expectedSha256']==c['normalizedSha256'] and c['differentByteCount']==0,'padding independent expected digest')
        check(all(actual[p:p+1]==b'\0' for p in pads),'zero archive odd padding')
    legacy,headers,pads=archive(indexed);legacy=bytearray(legacy)
    for p in headers:legacy[p+20:p+22]=struct.pack('<H',0o644)
    for p in pads:legacy[p]=0xa5
    check(em['padding/read-legacy-p.archive.a']==em['padding/read-legacy-x.archive.a']==bytes(legacy),'legacy archive unchanged snapshots')
    check(em['padding/read-legacy-p.stdout']==last[1],'legacy print exact member bytes')
    commands(pp['commands'],em,'padding/');check(len(pp['commands'])==18,'padding command count')

    # Ten historical applicable jobs, retaining explicit skipped duplicates.
    ci=json.loads((BASE/'historical-ci.json').read_text());required=[];skipped=[]
    expected_roles={('ccpp.yml','push','build-linux'),('ccpp.yml','pull_request','build-macos'),('ccpp.yml','pull_request','build-windows'),('wasm.yml','push','multi-language-cpm')}
    expected_roles|={(w,e,n) for w,n in [('cuf64-runtime.yml','cuf64'),('brickwright-smoke.yml','compile (fork-head)'),('brickwright-smoke.yml','compile (consumer-pin)')] for e in ('push','pull_request')}
    for r in ci['runs']['workflow_runs']:
        check(r['head_sha']==HEAD,'historical run head')
        if r['head_branch']!='work/em-rebuild-process-cleanup-20261201':
            check(r['head_branch']=='work/occam-retained-evidence-20261202' and r['conclusion']=='cancelled','known separate branch observation')
            skipped.append({'runId':r['id'],'kind':'separate follow-up branch','branch':r['head_branch'],'conclusion':r['conclusion']})
            continue
        if r['conclusion']=='skipped':skipped.append({'runId':r['id'],'kind':'workflow'});continue
        check(r['conclusion']=='success','historical run success')
        for j in ci['jobs'][str(r['id'])]['jobs']:
            role=(Path(r['path']).name,r['event'],j['name'])
            if role not in expected_roles:
                check(j['conclusion']=='skipped','excluded job is skipped');skipped.append({'runId':r['id'],'jobId':j['id'],'kind':'job'});continue
            expected_roles.remove(role)
            expected_skip=('Build and compile the established consumer pin' if j['name']=='compile (fork-head)' else 'Build and compile the candidate fork head' if j['name']=='compile (consumer-pin)' else None)
            non_success=[s for s in j['steps'] if s['conclusion']!='success']
            check(j['conclusion']=='success' and j['steps'] and (not non_success if expected_skip is None else len(non_success)==1 and non_success[0]['name']==expected_skip and non_success[0]['conclusion']=='skipped'),'historical actual steps')
            required.append({'workflow':r['path'],'event':r['event'],'runId':r['id'],'jobId':j['id'],'name':j['name'],'passedSteps':sum(s['conclusion']=='success' for s in j['steps']),'expectedSkippedSteps':[s['name'] for s in non_success]})
    check(not expected_roles and len(required)==10,'ten historical required jobs')
    job=json.loads((BASE/'macos-job-and-annotations.json').read_text())['job']['data']
    check(job['head_sha']==HEAD and job['conclusion']=='success' and len(job['steps'])==11 and job['runner_id'] and all(s['conclusion']=='success' for s in job['steps']),'macOS completed job')
    integration=json.loads((BASE/'concurrent-integration.json').read_text())
    check(integration['union_identity_passed'] and not integration['mismatching_paths'] and not integration['overlap'] and len(integration['main_delta'])==13,'new candidate integration observation')
    result={'status':'passed','scope':'Independent replay of retained macOS CI evidence; no new native-tool execution and no qualification of later 2c48ceb8 source.',
      'source':{'candidate':HEAD,'ciCheckout':CHECKOUT,'tree':TREE,'gitEntriesVerified':len(files),'sourceInventorySha256':inventory_sha,'linuxInventorySha256':linux_sha,'hostSymlinkModes':{'count':8,'macOS':0o755,'Linux':0o777,'note':'Git records symlink type/target, not host permission masks. These eight host masks explain the inventory hash difference.'}},
      'artifacts':artifact_summary,'retainedReferenceHashesChecked':rehashed_refs,
      'controls':{'optimizerCells':4,'optimizerOutputRoundtrips':8,'optimizerNegativeControls':2,'mipsControls':12,'mipsGeneratedFilesCompared':36,'cSourceCells':90,'cSourcePhysicalInputComparisonsReplayed':36,'cSourceComparisonsReported':37,'algolSourceMembers':42,'paddingControlsReported':18,'paddingWriteControlsReplayed':16,'paddingPrintControlsReplayed':1,'paddingExtractionReceiptOnly':1},
      'historicalRequiredJobs':required,'excludedDuplicateSkips':skipped,'macOSCompletedAt':job['completed_at'],
      'concurrentIntegration':integration,
      'limits':['Native compiler/codec/archiver executables and complete staged Algol archives are absent; their reported hashes and unchanged-during-run observations are not independently rehashed here.','Algol line counts remain observations; logical filenames, retained member hashes and decoded records were verified.','Padding extraction outputs were not retained; that one control is a recorded successful command/boolean plus unchanged archive snapshots.','This audit replays retained bytes and receipts, not live compiler, browser, emulator, or hardware execution.','Complete actual EM-library regeneration and the all-target WASM package are separate previously audited gates; these macOS metadata/padding artifacts do not repeat or replace them.','The new thirteen-path PR107 compiler/runtime integration requires fresh qualification. Old-source success is not current merge readiness.','Job-log connector retrieval failed with Transport closed; no complete native build-log review is claimed.']}
    (BASE/'audit.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({'status':result['status'],'source':result['source'],'controls':result['controls'],'historicalRequiredJobs':len(required),'retainedReferenceHashesChecked':rehashed_refs},indent=2))

if __name__=='__main__':
    main()
