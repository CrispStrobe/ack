#!/usr/bin/env python3
"""Check real Pascal, Modula-2 and BASIC diagnostics with native UBSan.

Small stubs replace target layout and operating-system calls only. Both textual
and compact numeric configurations compile; output, exit status, warning return,
missing/long source names and signed minima have independent expected values.
"""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[1]

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cc', default='cc')
    parser.add_argument('--output', type=Path, default=Path('.obj/runtime-diagnostics'))
    args = parser.parse_args()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    fixtures = {
        'pc-diagnostic.c':'lang/pc/libpc/catch.c',
        'm2-diagnostic.c':'lang/m2/libm2/catch.c',
        'basic-diagnostic.c':'lang/basic/lib/error.c',
        'basic-trap.c':'lang/basic/lib/trap.c',
        'basic-trpset.c':'lang/basic/lib/trpset.c',
        'lib.h':'lang/basic/lib/lib.h',
        'm2_traps.h':'lang/m2/include/m2_traps.h',
        'pc_err.h':'lang/pc/include/pc_err.h',
        'host.c':'tests/runtime-diagnostics/host.c',
    }
    identities = {}
    for target, source in fixtures.items():
        data = (ROOT/source).read_bytes()
        (output/target).write_bytes(data)
        identities[source] = hashlib.sha256(data).hexdigest()
    # The target's special EM absolute block has a fixed offset for FILN. Its
    # pointer layout is not a host C layout; use supplied values for this test.
    em = (ROOT/'h/em_abs.h').read_text()
    em = em.replace('#define LINO            (*(int    *)(_hol0()+LINO_AD))',
                    '#if RUNTIME == 1\n#define LINO test_line\n#endif')
    em = em.replace('#define FILN            (*(char  **)(_hol0()+FILN_AD))',
                    '#if RUNTIME == 1\n#define FILN test_file\n#endif')
    (output/'em_abs.h').write_text(em)
    (output/'pc.h').write_text('#include "pc_err.h"\n#define MAGIC 0252\n')
    (output/'libm2.h').write_text('/* OS and EM hooks supplied by host.c. */\n')
    rows = []
    configurations = [(runtime,text,1,0) for runtime in (1,2,3) for text in (0,1)]
    configurations += [(runtime,0,0,0) for runtime in (1,2)]
    configurations += [(3,0,1,1)]
    for runtime,text,context,monitor in configurations:
            name = f'runtime-{runtime}-text-{text}-context-{context}-monitor-{monitor}' 
            command = [args.cc,'-std=c99','-O1','-g','-fno-builtin',
                '-fsanitize=undefined','-fno-sanitize-recover=all',
                '-I',str(output),f'-DRUNTIME={runtime}',
                f'-DACKCONF_WANT_RUNTIME_ERROR_TEXT={text}',
                f'-DACKCONF_WANT_RUNTIME_SOURCE_CONTEXT={context}',
                f'-DACKCONF_BASIC_EM_TRAPS={monitor}',
                '-D__em22=1','-o',str(output/name),str(output/'host.c')]
            compiled = subprocess.run(command,capture_output=True,text=True,timeout=60)
            row = {'name':name,'compileCommand':command,'compileExitCode':compiled.returncode,
                   'compileLog':compiled.stdout+compiled.stderr}
            if compiled.returncode == 0:
                run = subprocess.run([str(output/name)],capture_output=True,text=True,timeout=10)
                row.update(exitCode=run.returncode,stdout=run.stdout,stderr=run.stderr,
                           passed=run.returncode==0)
            else:
                row['passed']=False
            rows.append(row)
            print(name, 'passed' if row['passed'] else 'FAILED',flush=True)
            if not row['passed']:
                print(row,flush=True)
    report = {'sources':identities,'cases':rows,'passed':all(r['passed'] for r in rows)}
    (output/'qualification.json').write_text(json.dumps(report,indent=2)+'\n')
    return 0 if report['passed'] else 1

if __name__ == '__main__':
    raise SystemExit(main())
