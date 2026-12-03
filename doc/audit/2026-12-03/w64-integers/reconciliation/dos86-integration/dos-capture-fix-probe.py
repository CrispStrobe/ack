#!/usr/bin/env python3
"""Probe only retained source functions with an isolated synthetic child tree."""
import ast
import hashlib
import json
import math
import os
from pathlib import Path
import signal
import subprocess
import sys
import threading
import time
import types

REPO = '/tmp/ack-963865bfbe75'
SOURCES = ['2bb507e47fb596ac3484b3312cafc6d5ddc727f9',
           '566b073d5025aff825ed30fa6d0ed08dcf3e4bff', 'worktree-fixed']
OUTPUT = Path('/tmp/ack-w64-final-963865bfbe75/dos-capture-fix-probe.json')


def probe(revision):
    source = (Path(REPO) / 'scripts/dos_execution.py').read_bytes() if revision == 'worktree-fixed' else subprocess.check_output(['git', '-C', REPO, 'show', revision + ':scripts/dos_execution.py'])
    tree = ast.parse(source)
    selected = []
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name in {'_require', '_timeout', '_drain', 'run_process'}:
            selected.append(node)
        elif isinstance(node, ast.Assign) and all(isinstance(t, ast.Name) and t.id == 'MAX_HOST_BYTES' for t in node.targets):
            selected.append(node)
    created = []

    def popen(*args, **kwargs):
        process = subprocess.Popen(*args, **kwargs)
        created.append(process)
        return process

    ns = {'math': math, 'os': os, 'signal': signal, 'threading': threading, 'time': time,
          'subprocess': types.SimpleNamespace(Popen=popen, PIPE=subprocess.PIPE, TimeoutExpired=subprocess.TimeoutExpired)}
    exec(compile(ast.Module(body=selected, type_ignores=[]), '<retained-dos-capture>', 'exec'), ns)
    # The direct child exits successfully; its descendant inherits both pipes.
    # Nothing touches the checkout or starts a compiler, emulator or network request.
    program = "import subprocess,sys; subprocess.Popen([sys.executable,'-c','import time; time.sleep(30)']); print('parent-exited',flush=True)"
    command = [sys.executable, '-c', program]
    start = time.monotonic()
    result = None
    cleanup = {'ownedProcessGroupOnly': True, 'killed': False}
    try:
        result = ns['run_process'](command, '/tmp', None, 0.25)
        elapsed = time.monotonic() - start
        process = created[0]
        try:
            os.killpg(process.pid, 0)
            group_alive = True
        except ProcessLookupError:
            group_alive = False
        observed = {'source': revision, 'moduleSha256': hashlib.sha256(source).hexdigest(),
                    'requestedTimeoutSeconds': 0.25, 'elapsedSeconds': round(elapsed, 6),
                    'directChildReturnCode': process.poll(),
                    'ownedProcessGroupPresentAtReturn': group_alive, 'record': result}
    finally:
        for process in created:
            try:
                os.killpg(process.pid, signal.SIGKILL)
                cleanup['killed'] = True
            except ProcessLookupError:
                pass
            process.wait(timeout=5)
        # Readers are daemon threads; allow their EOF cleanup after our group kill.
        for thread in threading.enumerate():
            if thread is not threading.current_thread() and thread.daemon:
                thread.join(timeout=1)
    observed['cleanup'] = cleanup
    return observed


results = [probe(revision) for revision in SOURCES]
old, new, fixed = results
reproduced = (old['record']['timedOut'] is True and
              new['record']['timedOut'] is False and new['record']['exitCode'] == 0 and
              new['elapsedSeconds'] >= 9 and new['ownedProcessGroupPresentAtReturn'])
fixed_passed = (fixed['record']['timedOut'] is True and fixed['record']['captureComplete'] is True and fixed['elapsedSeconds'] < 2 and not fixed['ownedProcessGroupPresentAtReturn'] and fixed['record']['stdoutHex'] == old['record']['stdoutHex'])
report = {'schema': 'ack-pr145-process-capture-fix-verification-v1', 'fixedBehaviorPassed': fixed_passed,
          'scope': 'Isolated synthetic host process/descendant probe, source functions loaded by AST only; no repository mutation, compiler rerun or emulator execution.',
          'reproduced': reproduced, 'results': results,
          'finding': 'The changed helper waits only for the direct child and does not require pipe EOF. It can return successful/non-timeout status after ten seconds despite a 0.25-second deadline while an owned descendant still holds capture pipes.',
          'recommendation': 'Use one monotonic deadline covering process completion and stream EOF. If a reader has not completed by that deadline, terminate the owned process group, finish bounded draining/cleanup, and return a timeout or explicit incomplete-capture failure. Never treat alive capture readers as a successful completed capture.',
          'neededControls': ['direct child exits zero while descendant holds both pipes', 'descendant emits after direct-parent exit and before/after deadline', 'normal simultaneous stdout/stderr flood keeps exact cap and total counts', 'direct-child timeout preserves prefix and terminates the process group', 'failure/exception cleanup marks unfinished capture and avoids leaked descendants']}
report['probeSha256'] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
OUTPUT.write_text(json.dumps(report, indent=2) + '\n')
print(json.dumps(report, indent=2))
raise SystemExit(0 if reproduced and fixed_passed else 1)
