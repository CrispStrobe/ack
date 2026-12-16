# Maintained EM monitor extensions

The full `util/int` interpreter preserves the Version 7 monitor calling
convention: arguments occupy the EM stack in C order, successful calls return
results followed by a zero error word, and failed calls return the target
error number twice. Host `errno` numbers are translated to the EM target ABI;
Emscripten's error numbers are not the Version 7 numbers.

The shared definitions are in `h/em_mon.h`. They are installed with the EM
headers so programs and interpreter agree without using host system headers.

| Monitor | Arguments | Behavior |
| --- | --- | --- |
| 3 | descriptor, destination pointer, byte count | A positive read must have a valid destination for the entire requested span before the host read begins. An invalid span returns `EFAULT` without consuming input. A zero-byte read does not require a mapped destination. |
| 5 | path pointer, access word | Historical two-argument open, access 0/1/2. Additional creation flags are rejected because there is no mode argument. Existing V7 images remain usable. |
| 62 | descriptor, command, flags (three words) | `F_GETFL` and `F_SETFL`, including setting and clearing append/nonblocking flags on the shared open-file description. |
| 63 | path pointer, flags word, mode word | Open with explicitly translated access/create/exclusive/truncate/append/nonblocking flags. The C wrapper reads its variadic mode only when `O_CREAT` is present. |

`O_CREAT` and `O_EXCL` are passed together to the real host open operation.
There is no check-then-create fallback. Unknown flag bits and unsupported
fcntl commands return `EINVAL`. Normal two-argument C `open(path, flags)`
remains valid when creation is not requested. Fortran `STATUS='NEW'` and
scratch-file creation can use this contract on EM22 and EM44.

On native POSIX hosts, monitor 54 translates the supported Version 7 sgtty
requests `TIOCGETP`, `TIOCSETP`, and `TIOCSETN` to real termios operations.
Supported fields include the standard historical baud indices, erase/kill,
echo, newline mapping, cbreak/raw, and parity flags. Unsupported delay/mode
bits and unrepresentable baud rates fail. Memory access retains the
interpreter's ordinary bounds, type and alignment checks. The browser host
returns `ENOTTY` for these requests: Emscripten's default successful no-op
terminal setter is not used.

Two Emscripten 4.0.23 filesystem behaviors need explicit adaptation. Its
`F_SETFL` implementation only ORs flags, so the interpreter updates the
existing shared stream flags to support clearing them while preserving
other flags. Its PIPEFS read reports `EAGAIN` for an empty pipe even after
all writers close; the interpreter reports EOF only after inspecting the
actual pipe buffers and every live descriptor, including duplicated writer
ends. An empty pipe with any writer still alive remains not ready. These
checks do not add asynchronous host-process scheduling to a synchronous
Wasm worker.

## Controls

`tests/int/monitor.c`, linked with `tests/int/legacy-open.e`, exercises both
monitor generations through actual emitted EM. It checks append data,
shared flags across `dup`, clearing flags, empty pipe readiness, duplicated
writer lifetime, EOF, ordinary file errors, unsupported operations, atomic
exclusive creation, preserved existing file bytes, and creation modes.
The host gate also checks that a rejected destination leaves queued input
available and that a zero-byte read leaves it untouched.
An intentionally wrong append oracle exits 71. The host gate compares
native and Wasm stdout, exit status, complete interpreter logs, output bytes,
and file modes, using fresh bounded workers.

```
node tests/wasm/em-int-host.mjs --package PACKAGE --native-int EM_INT \
  --ackdir STAGING --platform em22 --output OUTPUT
```

The first source checkpoint passed all 71 EM22 native/Wasm controls, including
the existing floating, bounds, file/argv and malformed-image controls. The
complete receipt is `audit/2026-11-30/occam-em/monitor-em22.json.gz`.
The small `util/emvm` interpreter does not implement these extensions and is
not qualified for this file/terminal contract.
