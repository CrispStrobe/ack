#!/usr/bin/env python3
"""Exercise the two MINIX trace predicates with synthetic compiler output.

Run from a checkout of the candidate or this evidence commit. The command and
file readers are test doubles. Native compiler execution and the entire raw
file audit belong to the separate Linux CI job.
"""
import importlib.util
from pathlib import Path
import sys


def load_source(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / 'scripts'))
producer = load_source('pilot', ROOT / 'scripts/test-minix68k-pilot.py')
auditor = load_source('auditor', ROOT / 'doc/audit/2026-12-03/minix68k-pilot/audit-pilot.py')

class Bag:
    pass

class File:
    def __init__(self, path):
        self.path = path
        self.name = path.split('/')[-1]
    def __truediv__(self, name):
        return File(self.path + '/' + name)
    def __str__(self):
        return self.path
    def is_file(self):
        return self.name in files
    def stat(self):
        state = Bag()
        state.st_size = len(files[self.name])
        return state
    def read_bytes(self):
        return files[self.name]

def require(condition, message):
    if not condition:
        raise RuntimeError(message)

os = Bag()
os.environ = {}
args = Bag()
args.staging = File('/sdk')
args.output = File('/output')
args.timeout = 30
files = {}
exit_code = 0
timed_out = False
stored_argv = []
def command(argv, directory, timeout, stem, environment):
    assert timeout == 30 and stem == 'optimization' and environment == {'ACKDIR': '/sdk'}
    stored_argv[:] = [str(x) for x in argv]
    return {'exitCode': exit_code, 'timedOut': timed_out, 'command': list(stored_argv)}

def recorded(path, root):
    return {'path': str(path)[len(str(root)) + 1:]}


class Replay:
    driver = '/sdk/bin/ack'
    def command(self, observation, directory, stem, expected):
        assert directory == 'pilot/' + name + '/' and stem == 'optimization'
        require(observation['command'] == expected, 'wrong command')
        require(observation['exitCode'] == 0 and not observation['timedOut'], 'failed compiler')
        return files['optimization.stdout'], files['optimization.stderr']
    def record(self, artifact, directory, expected):
        assert directory == 'pilot/'
        require(artifact['path'] == expected, 'wrong artifact')
        return files['optimization.e']


producer.os = os
producer.command = command
producer.recorded = recorded
optimization_probe = producer.optimization_probe
Replay.optimization_probe = auditor.Audit.optimization_probe

def run_producer():
    return optimization_probe(args, File('/output/' + name), level)

def run_auditor():
    return Replay().optimization_probe(receipt, name, level)

def rejected(action):
    try:
        action()
    except (RuntimeError, ValueError):
        return
    raise AssertionError('accepted invalid input')

def trace(stages):
    return ''.join(stage + ' main.c\n' for stage in stages).encode()

passed = []
for name in ('hello-O0', 'hello-O1', 'integers-O0', 'integers-O1'):
    level = int(name[-1])
    correct = ['cpp', 'cem'] + (['opt'] if level else []) + ['decode']
    for stream in ('stdout', 'stderr'):
        files = {'optimization.stdout': b'', 'optimization.stderr': b'', 'optimization.e': b' mes 2,2,4\n'}
        stream_path = 'optimization.' + stream
        files[stream_path] = trace(correct)
        receipt = run_producer()
        assert receipt['stages'] == correct
        assert stored_argv == ['/sdk/bin/ack', '-v', '-mminix68k', '-O' + str(level), '-c.e', '-o', 'optimization.e', 'main.c']
        run_auditor()
        passed.append((name, 'accept-' + stream))

    # A claimed trace can agree with a changed raw stream and still select the wrong level.
    bad = ['cpp', 'cem'] + ([] if level else ['opt']) + ['decode']
    files['optimization.stderr'] = trace(bad)
    receipt['stages'] = bad
    rejected(run_producer)
    rejected(run_auditor)
    passed.append((name, 'opposite-level'))
    files['optimization.stderr'] = trace(correct)
    rejected(run_auditor)
    passed.append((name, 'changed-summary'))
    receipt['stages'] = correct
    saved = receipt['command']['command'][3]
    receipt['command']['command'][3] = '-O' + str(1 - level)
    rejected(run_auditor)
    receipt['command']['command'][3] = saved
    passed.append((name, 'changed-command'))
    files['optimization.stdout'] = b'compiler diagnostic\n'
    rejected(run_producer)
    rejected(run_auditor)
    files['optimization.stdout'] = b''
    passed.append((name, 'second-stream'))
    files['optimization.stderr'] = trace(correct[::-1])
    rejected(run_producer)
    rejected(run_auditor)
    files['optimization.stderr'] = trace(correct)
    passed.append((name, 'wrong-stage-order'))
    files['optimization.e'] = b''
    rejected(run_producer)
    rejected(run_auditor)
    files['optimization.e'] = b' mes 2,2,4\n'
    passed.append((name, 'empty-artifact'))
    exit_code = 1
    rejected(run_producer)
    exit_code = 0
    receipt['command']['exitCode'] = 1
    rejected(run_auditor)
    passed.append((name, 'compiler-failure'))

print(len(passed), 'trace scenarios passed')
