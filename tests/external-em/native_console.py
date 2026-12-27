"""Shared process-deadline and input controls for the native EM interpreter."""

import os
import selectors
import signal
import subprocess
from time import monotonic


def check(ok, message):
    if not ok:
        raise ValueError(message)


def native_deadline(argv, cwd, env):
    ready = b"ready\n"
    mode = argv[-1]
    with subprocess.Popen(argv, cwd=cwd, env=env, stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE) as process:
        try:
            prefix = bytearray()
            deadline = monotonic() + 10
            with selectors.DefaultSelector() as selector:
                selector.register(process.stdout, selectors.EVENT_READ)
                while len(prefix) < len(ready):
                    check(selector.select(max(0, deadline - monotonic())), f"native {mode} guest never became ready")
                    part = os.read(process.stdout.fileno(), len(ready) - len(prefix))
                    check(part, f"native {mode} guest closed stdout before the readiness marker")
                    prefix.extend(part)
            check(prefix == ready, f"native {mode} guest emitted an unexpected readiness marker")
            try:
                process.wait(timeout=0.1)
            except subprocess.TimeoutExpired:
                pass
            else:
                raise ValueError(f"native {mode} guest exited before the deadline")
        finally:
            if process.poll() is None:
                process.kill()
            tail, stderr = process.communicate(timeout=10)
        check(process.returncode == -signal.SIGKILL and not tail and not stderr,
              f"native {mode} guest failed to stop cleanly at the process deadline")
    return {"readyHex": ready.hex(), "termination": "SIGKILL"}


def native_input_controls(binary, image):
    ready = b"ready\n"
    argv = [binary, "-n100000", image.name, "read-byte"]
    cwd = image.parent
    env = {"LANG": "C", "PATH": "/"}
    blocked = native_deadline(argv, cwd, env)

    for stdin, stdout, status in ((b"\xff", ready + b"\xff", 0), (b"", ready, 4)):
        recovered = subprocess.run(argv, cwd=cwd, env=env, input=stdin, capture_output=True, timeout=10)
        check((recovered.returncode, recovered.stdout, recovered.stderr) == (status, stdout, b""),
              "native read after cancellation disagrees with the buffered input or EOF oracle")
    return {**blocked, "instructionLimit": 100000,
            "bufferedInputExit": 0, "eofExit": 4}
