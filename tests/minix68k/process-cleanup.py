#!/usr/bin/env python3
"""Exercise the actual nested-session timeout cleanup used by the pilot.

A simulated compiler starts a grandchild that continues writing after its
parent. The historical outer SIGKILL-only behavior must leave that writer
running, while the actual wrapper + harness SIGTERM path must stop both.
Only test-owned recorded process groups are cleaned up. Linux /proc distinguishes
dead zombies from live processes without confusing a delayed reap with a leak.
"""
import argparse
import importlib.util
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts'))
spec = importlib.util.spec_from_file_location('minix_build_gate', ROOT / 'scripts/check-minix68k-pilot.py')
gate = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gate)

GRANDCHILD = '''import sys,time
with open(sys.argv[1], "ab", buffering=0) as output:
    while True:
        output.write(b"late write\\n")
        time.sleep(0.02)
'''

CHILD = '''import json,os,subprocess,sys,time
from pathlib import Path
root = Path(sys.argv[1])
grandchild = subprocess.Popen([sys.executable, "-c", sys.argv[2], str(root / "writes.log")])
(root / "processes.json").write_text(json.dumps({
    "child": os.getpid(), "grandchild": grandchild.pid, "group": os.getpgrp()}))
while True:
    time.sleep(1)
'''

PARENT = '''import importlib.util,signal,sys
from pathlib import Path
root, output = Path(sys.argv[1]), Path(sys.argv[2])
sys.path.insert(0, str(root / "scripts"))
spec = importlib.util.spec_from_file_location("pilot", root / "scripts/test-minix68k-pilot.py")
pilot = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pilot)
signal.signal(signal.SIGTERM, pilot.terminate_requested)
pilot.command([sys.executable, "-c", sys.argv[3], str(output), sys.argv[4]],
              output, 20, "nested-compiler")
'''


def state(pid):
    try:
        text = Path('/proc', str(pid), 'stat').read_text()
    except FileNotFoundError:
        return 'absent'
    return text[text.rfind(')') + 2:].split()[0]


def running(pid):
    return state(pid) not in ('absent', 'Z', 'X')


def cleanup(directory):
    path = directory / 'processes.json'
    if not path.exists():
        return
    process = json.loads(path.read_text())
    gate.require(process['group'] == process['child'] and process['group'] != os.getpgrp(),
                 'only the independently created test child group may be stopped')
    if running(process['child']):
        gate.require(os.getpgid(process['child']) == process['group'], 'test child changed process group')
    if running(process['grandchild']):
        gate.require(os.getpgid(process['grandchild']) == process['group'], 'test grandchild changed process group')
    try:
        os.killpg(process['group'], signal.SIGKILL)
    except ProcessLookupError:
        pass
    deadline = time.monotonic() + 0.4
    while any(running(process[key]) for key in ('child', 'grandchild')) and time.monotonic() < deadline:
        time.sleep(0.01)
    gate.require(not any(running(process[key]) for key in ('child', 'grandchild')),
                 'test cleanup left a child process running')


def old_kill_only(argv, directory):
    """The former outer command cleanup, retained only as a failing control."""
    result = {'timeoutSeconds': 1, 'timedOut': False, 'behavior': 'historical SIGKILL-only outer cleanup'}
    with (directory / 'outer.stdout').open('xb') as out, (directory / 'outer.stderr').open('xb') as err:
        process = subprocess.Popen(argv, cwd=ROOT, stdout=out, stderr=err, start_new_session=True)
        try:
            try:
                process.wait(timeout=1)
            except subprocess.TimeoutExpired:
                result['timedOut'] = True
        finally:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            result['exitCode'] = process.wait()
    return result


def trial(output, name, fixed):
    directory = output / name
    directory.mkdir()
    argv = [sys.executable, '-c', PARENT, str(ROOT), str(directory), CHILD, GRANDCHILD]
    try:
        result = (gate.command(argv, ROOT, 1, directory, 'outer') if fixed
                  else old_kill_only(argv, directory))
        gate.require(result['timedOut'], 'outer command did not exercise its timeout')
        processes = json.loads((directory / 'processes.json').read_text())
        log = directory / 'writes.log'
        before = log.read_bytes()
        gate.require(before, 'grandchild must actually write before the outer timeout')
        first_states = {key: state(processes[key]) for key in ('child', 'grandchild')}
        time.sleep(0.2)
        after = log.read_bytes()
        last_states = {key: state(processes[key]) for key in ('child', 'grandchild')}
        alive = any(running(processes[key]) for key in ('child', 'grandchild'))
        detected_leak = before != after and alive
        if fixed:
            gate.require(before == after and not alive,
                         'fixed nested timeout left late writes or a live descendant')
        else:
            gate.require(detected_leak, 'old kill-only behavior did not reproduce the descendant leak')
        return {'id': name, 'status': 'passed', 'command': result,
                'detectedLeak': detected_leak, 'bytesAtFailureCapture': len(before),
                'bytesAfterObservation': len(after), 'statesAtCapture': first_states,
                'statesAfterObservation': last_states,
                'expectation': 'no descendants or writes' if fixed else 'old behavior must leak'}
    finally:
        cleanup(directory)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if not sys.platform.startswith('linux'):
        parser.error('this process-state qualification uses Linux /proc')
    output = args.output.resolve()
    if output.exists():
        parser.error('a fresh output directory is required')
    output.mkdir(parents=True)
    signal.signal(signal.SIGTERM, gate.terminate_requested)
    started = time.monotonic()
    summary = {'schemaVersion': 1, 'status': 'failed', 'controls': [], 'errors': []}
    try:
        summary['controls'].append(trial(output, 'old-kill-only', False))
        summary['controls'].append(trial(output, 'nested-graceful-cleanup', True))
        summary['status'] = 'passed'
    except Exception as error:
        summary['errors'].append(str(error))
    finally:
        for directory in output.iterdir():
            if directory.is_dir():
                cleanup(directory)
    summary['seconds'] = time.monotonic() - started
    gate.write_json(output / 'summary.json', summary)
    print(json.dumps(summary, indent=2))
    return 0 if summary['status'] == 'passed' else 1


if __name__ == '__main__':
    raise SystemExit(main())
