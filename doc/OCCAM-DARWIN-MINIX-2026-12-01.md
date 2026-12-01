# Occam on Darwin and Minix

The restored Occam runtime now has real adapters for `osx386`, `osxppc`, and
`minix68k`. All three compile and link the 14 qualified fixture sources at
`-O0` and `-O1`: 84 complete target binaries. This is compile/link evidence;
no Darwin or Minix OS execution is claimed. The four Linux targets and full
EM22/EM44 hosts retain their separate execution qualifications.

## Platform contracts

Darwin uses its actual `fcntl` syscall 92 and existing `ioctl` syscall 54.
The adapter reads each descriptor's current flags, temporarily enables
`O_NONBLOCK`, performs the buffered read, and restores the original flags.
It distinguishes Darwin's `EAGAIN=35` from EOF and other I/O failures. The
common ACK header has `EAGAIN=11`; using that constant here would make an
empty pipe abort instead of allowing an Occam ALT guard to yield.

The 32-bit Darwin terminal layout has four 32-bit flag fields, 20 control
bytes, and two 32-bit speed fields. Its size is checked at compile time as
44 bytes. TIOCGETA/TIOCSETA are `0x402c7413`/`0x802c7414`; VMIN/VTIME are
indices 16/17. TEXT enables canonical input, echo and newline conversion.
Occam RAW uses cbreak behavior, retaining signal handling and unrelated
terminal settings. A real nonterminal ENOTTY result means that the stream
has no terminal modes; other failures remain fatal.

These constants and layouts were checked against the Apple XNU `xnu-792`
sources corresponding to the maintained 32-bit Darwin ABI:

- [System calls](https://github.com/apple-oss-distributions/xnu/blob/xnu-792/bsd/kern/syscalls.master)
- [File flags](https://github.com/apple-oss-distributions/xnu/blob/xnu-792/bsd/sys/fcntl.h)
- [Errors](https://github.com/apple-oss-distributions/xnu/blob/xnu-792/bsd/sys/errno.h)
- [Terminal layout](https://github.com/apple-oss-distributions/xnu/blob/xnu-792/bsd/sys/termios.h)
- [Terminal requests](https://github.com/apple-oss-distributions/xnu/blob/xnu-792/bsd/sys/ttycom.h)
- [Request encoding](https://github.com/apple-oss-distributions/xnu/blob/xnu-792/bsd/sys/ioccom.h)

Minix uses the existing real FS-message `fcntl` and `ioctl` implementations.
It shares the sgtty adapter with full EM hosts, selecting Minix's supported
TIOCSETP request instead of EM's TIOCSETN. Its descriptor uses 2-byte words
and 4-byte pointers; the ordinary compiler, runtime layout checks and final
link accept that ABI. Running coroutine restoration and terminal operations
under a Minix OS remains a required qualification before an execution claim.

## Reproduction

```
python3 scripts/test-occam-platform-links.py \
  --staging /path/to/complete/staging \
  --output .obj/occam-darwin-minix
```

The harness copies staging before modifying it, records SHA-256 hashes for
every staged file and every runtime/fixture input, compiles the adapter and
coroutine objects with at most two workers, archives them, and links all
fixtures through the installed ACK driver. It records each exact command,
diagnostic, image size and hash. Every cell explicitly has
`execution: not-run:no-OS-runner`. It does not use dummy syscall definitions
or relax compiler/runtime checks.

Fixtures cover hello, nested PAR/channels and ALT, signed 32-bit integers,
arrays and strings, repeated byte stores, named-file roundtrips, console
input, terminal mode requests, formatted output, matrix arithmetic, and the
bounds/deadlock programs. Linking the last two does not qualify their
runtime diagnostic behavior on these OSes.

The retained full receipt is
`doc/audit/2026-12-01/occam-platforms/darwin-minix.json.gz`.
