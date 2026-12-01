# Linux POSIX header status — 2026-12-01

This records the Linux-only headers added after the ANSI C corpus dependency
survey. They are platform headers under `plat/linux/include`, shared by the
i386, 68k, MIPS and PowerPC Linux targets.

## Implemented

### `<termios.h>`

- Linux 32-bit UAPI `struct termios` layout, with 32 `c_cc` slots so the
  buffer is large enough for the MIPS layout.
- `tcgetattr`/`tcsetattr` wrap `TCGETS`/`TCSETS`/`TCSETSW`/`TCSETSF` through
  the existing `ioctl` wrapper.
- `cfgetispeed`, `cfgetospeed`, `cfsetispeed`, `cfsetospeed` and
  `cfmakeraw`.
- The implementation lives in `plat/linux/libsys/termios.c`; it deliberately
  does not pull in libc allocation, so libsys has no extra link-order
  dependency.

### `<dirent.h>`

- Linux `struct dirent` plus `DIR`, `opendir`, `readdir`, `closedir`,
  `rewinddir`, `telldir` and `seekdir`.
- `readdir` uses the old `getdents(2)` ABI through `__NR_getdents` and parses
  the kernel's variable-length records directly.
- `DIR` objects and their 4 KiB buffers come from a fixed eight-slot pool in
  `plat/linux/libsys/dirent.c`, so the directory API does not depend on
  `malloc` from libc.

## Not added

### `<sys/mman.h>`

The syscall header exists, but an `mmap` wrapper needs a six-argument
per-architecture stub (`mmap`/`mmap2`), not the three-argument `_syscall`
helper used by the existing Linux libsys routines. Adding the declarations
without that stub would turn compile failures into link failures. This remains
an explicit porting task.

## Qualification

`tests/posix/linux-headers.c` compiles, links and runs on `linux386` and
`linux68k` under QEMU, and `scripts/check-c-runtime.sh` compiles it for
`linux386`, `linux68k`, `linuxmips` and `linuxppc`.

The headers are Linux platform headers; they are not exported to CP/M, DOS,
macOS or the 8051/VideoCore targets.
