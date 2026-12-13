# Windows x86 console target (PLAN P3, T-WIN32)

## R-4 on 12 December 2026

All 12 [Windows fixtures](https://github.com/CrispStrobe/ack/actions/runs/48717133954/artifacts/16492128609)
exited 139. Each had 11 valid lookup entries but an empty import address
table. In `hello42.exe`, startup reaches the indirect `GetCommandLineA`
call at RVA `0x41f3` through a zero at `0x524c`. The lookup entry is
`0x909e`. The next word after the 11 slots is `0x00404277`, part of
another object. Appending a zero in the writer alone would corrupt it.

The [PE format](https://learn.microsoft.com/en-us/windows/win32/debug/pe-format#import-address-table)
requires matching unbound tables. Both independent PE32 console launchers
checked here (distlib `t32.exe` and setuptools `cli-32.exe`) have this layout.
The updated assembly reserves a terminator. `apelod` checks that it is
available and writes both tables from the same list. Directory 12 now
covers 48 bytes. The native target job compares the images against EM44
and includes a standalone return-42 program. Passing the structural
checks alone does not establish that Windows executed the images.

### Native result on b19fecc8

The [Windows artifact](https://github.com/CrispStrobe/ack/actions/runs/48969893096/artifacts/16618089037)
contained matching stdout, stderr and status for the original 12 programs.
`return42.exe` alone failed to load. The shell returned 126 and reported
an executable format error. Its empty `.data` section had the same RVA
as `.bss` (0x3000) and pointed at the raw data for `.idata`.

The Linux SDK reproduced the failing executable byte for byte. Omitting
the empty header changes only the section count and table. The first
payload still starts at 0x400 and the file still has 9,728 bytes.
Its revised SHA-256 is
`4a6b78dac7c0227659654809f3d83eb4c10fc355f8cd3e75ad487e18e12df95a`.
The 12 other images stayed byte-identical at fixed source paths. The
native gate must verify all 13, including an exit status of 42 and
empty stdout and stderr for the minimal program.

## Earlier development notes

Working branch: `feat/win32-target` in `/Users/christianstrobele/code/local/ack-win32`,
from `origin/main` of CrispStrobe/ack. Backend: the existing i386 ncg, as used
by `plat/linux386` and `plat/msdos386`; no new backend.

Everything below was run. Where a step failed, the real error is quoted.

## M1 — PE/COFF writer: util/amisc/apelod

`util/amisc/apelod.c` (man page `apelod.1`, registered in
`util/amisc/build.py`) reads an absolute ack.out file exactly like `aelflod`
does and writes a PE32 console image for i386:

- sections `.text`, `.rdata`, `.data`, `.bss` taken from the ack TEXT, ROM, DATA
  and BSS segments, in that order. As in `aelflod`, a segment's size is the gap
  up to the next segment's base, so the padding is written as zeros.
- one extra section, `.idata`, which holds the import directory. It is placed
  on the first 0x1000 boundary after `.bss`. The loader is the only reader of
  that section, so no code refers to it and it does not disturb the fixed
  addresses led computed.
- `ImageBase` 0x400000, `SectionAlignment` 0x1000, `FileAlignment` 0x200,
  subsystem 3 (console), `SizeOfStackReserve` 1 MiB, checksum 0,
  `TimeDateStamp` 0 (reproducible), `IMAGE_FILE_RELOCS_STRIPPED` set: the image
  has no relocation table and must load at its base.
- 64-byte MZ header + classic "This program cannot be run in DOS mode" stub,
  `e_lfanew` = 0x80, then the PE signature at 0x80.
- imports are discovered from the symbol table, not from a fixed list: every
  symbol named `__imp_<name>` in `.text`/`.rdata` is one 4-byte IAT slot, and
  the platform code calls it with `call (__imp_<name>)`. The slots must be
  adjacent and in ascending address order (apelod sorts them and refuses
  otherwise), because a PE import address table is one contiguous array of
  equally sized pointers. `FirstThunk` is that array; `OriginalFirstThunk`
  points at the name table apelod builds in `.idata`. All imports are
  attributed to `kernel32.dll`.

Rationale for this over a fixed import list in the writer: the platform's
assembly decides what it calls, so adding a kernel32 function to libsys only
means adding one `.space 4` slot in the platform's assembly, and the writer
needs no change. apelod refuses instead of mis-linking when the slots are not
a contiguous array.

The refusals were exercised as well (apelod removes a half-written output
file when it gives up, so nothing is left behind):

```
$ A=.obj/nat/staging
$ $A/lib/ack/em_led -a0:4 -a1:4 -a2:4 -a3:4 -b0:0x08048054 \
    -o .obj/t/win32/m1l.out .obj/t/win32/m1exit.o
$ $A/bin/apelod .obj/t/win32/m1l.out /tmp/no4.exe
.obj/nat/staging/bin/apelod: segment 0 at 0x8048054 is not on a 0x1000-byte boundary relative to the image base.
$ $A/bin/apelod .obj/t/win32/ret42l.out /tmp/no.exe
.obj/nat/staging/bin/apelod: this isn't an ack object file.
$ ls /tmp/no*.exe
ls: /tmp/no*.exe: No such file or directory
```

Build:

```
mkdir -p .obj/nat/tmp
sed 's/^PLATS = all$/PLATS = em44 linux386 msdos386 cpm/' Makefile > .obj/nat/Makefile
TMPDIR=$PWD/.obj/nat/tmp PYTHONPATH=/Users/christianstrobele/code/local/ack/.obj/python-deps \
  gmake -f .obj/nat/Makefile OBJ=.obj/nat PREFIX=$PWD/.obj/nat/staging LUA=lua \
  NINJA='ninja -j3' AB_SANDBOX=no +compiler +em-interpreter .
TMPDIR=$PWD/.obj/nat/tmp PYTHONPATH=/Users/christianstrobele/code/local/ack/.obj/python-deps \
  gmake -f .obj/nat/Makefile OBJ=.obj/nat PREFIX=$PWD/.obj/nat/staging LUA=lua \
  NINJA='ninja -j3' AB_SANDBOX=no util/amisc/+all
```

(Note the ACK build target syntax: `util/amisc/+all`, not `util/amisc+all`.)

### M1 check without a platform yet

The writer can be exercised before `plat/win32` exists by assembling a
hand-written program that calls `ExitProcess` through an import slot and
linking it by hand at the addresses win32 will use:

`.obj/t/win32/m1exit.s`:
```
.sect .text
.sect .rom
.sect .data
.sect .bss
.define begtext, begdata, begbss, __imp_ExitProcess
.sect .text
begtext:
	push 42
	call (__imp_ExitProcess)
	hlt
.sect .rom
	.align 4
__imp_ExitProcess:
	.space 4
	.data4 0     ! Required by the current writer (see R-4)
.sect .data
	.align 4
begdata:
.comm .trppc, 4
.comm .ignmask, 4
.comm _errno, 4
.sect .bss
	.align 4
begbss:
```

```
A=.obj/nat/staging
$A/lib/ack/linux386/as - -o .obj/t/win32/m1exit.o < .obj/t/win32/m1exit.s
$A/lib/ack/em_led -a0:0x1000 -a1:0x1000 -a2:0x1000 -a3:0x1000 -b0:0x401000 \
  -o .obj/t/win32/m1exit.out .obj/t/win32/m1exit.o
$A/bin/apelod -v .obj/t/win32/m1exit.out .obj/t/win32/m1exit.exe
```

`apelod -v` output:

```
        rva      size     file     name
  00001000 00001000 00001000 .text
  00002000 00001000 00001000 .rdata
  00003000 00001000 00001000 .data
  00004000 00000000 00000000 .bss
  00004000 0000004c 00000200 .idata
image  : 00005000 headers 00000400 entry 00001000
imports: 1 from kernel32.dll
  00402000 ExitProcess
```

### M1 check with an independent reader

llvm-readobj 23.1.6 from Homebrew (`/opt/homebrew/opt/llvm/bin/llvm-readobj`,
not on PATH by default), with
`--file-headers --sections --coff-imports`:

```
File: .obj/t/win32/m1exit.exe
Format: COFF-i386
Arch: i386
AddressSize: 32bit
ImageFileHeader {
  Machine: IMAGE_FILE_MACHINE_I386 (0x14C)
  SectionCount: 5
  TimeDateStamp: 1970-01-01 00:00:00 (0x0)
  OptionalHeaderSize: 224
  Characteristics [ (0x10F)
    IMAGE_FILE_32BIT_MACHINE (0x100)
    IMAGE_FILE_EXECUTABLE_IMAGE (0x2)
    IMAGE_FILE_LINE_NUMS_STRIPPED (0x4)
    IMAGE_FILE_LOCAL_SYMS_STRIPPED (0x8)
    IMAGE_FILE_RELOCS_STRIPPED (0x1)
  ]
}
ImageOptionalHeader {
  Magic: 0x10B
  SizeOfCode: 4096
  AddressOfEntryPoint: 0x1000
  BaseOfCode: 0x1000
  BaseOfData: 0x2000
  ImageBase: 0x400000
  SectionAlignment: 4096
  FileAlignment: 512
  Subsystem: IMAGE_SUBSYSTEM_WINDOWS_CUI (0x3)
  SizeOfImage: 20480
  SizeOfHeaders: 1024
  ...
    ImportTableRVA: 0x4000
    ImportTableSize: 0x28
```

and the section table it reports (`--sections`, one block per section):

```
  Section {
    Name: .text (2E 74 65 78 74 00 00 00)
    VirtualSize: 0x1000
    VirtualAddress: 0x1000
    RawDataSize: 4096
    PointerToRawData: 0x400
    Characteristics [ (0x60000020)
      IMAGE_SCN_CNT_CODE (0x20)
      IMAGE_SCN_MEM_EXECUTE (0x20000000)
      IMAGE_SCN_MEM_READ (0x40000000)
    ]
  }
  Section {
    Name: .rdata (2E 72 64 61 74 61 00 00)
    VirtualSize: 0x1000
    VirtualAddress: 0x2000
    RawDataSize: 4096
    PointerToRawData: 0x1400
    Characteristics [ (0x40000040)
  ...
  Section {
    Name: .bss (2E 62 73 73 00 00 00 00)
    VirtualSize: 0x0
    VirtualAddress: 0x4000
    RawDataSize: 0
    PointerToRawData: 0x0
    Characteristics [ (0xC0000080)
      IMAGE_SCN_CNT_UNINITIALIZED_DATA (0x80)
      IMAGE_SCN_MEM_READ (0x40000000)
      IMAGE_SCN_MEM_WRITE (0x80000000)
    ]
  }
  Section {
    Name: .idata (2E 69 64 61 74 61 00 00)
    VirtualSize: 0x4C
    VirtualAddress: 0x4000
    RawDataSize: 512
    PointerToRawData: 0x3400
    Characteristics [ (0x40000040)
```

and the import directory:

```
Import {
  Name: kernel32.dll
  ImportLookupTableRVA: 0x4028
  ImportAddressTableRVA: 0x2000
  Symbol: ExitProcess (0)
}
```

(`objdump -i` on this Mac, Apple LLVM 17, lists no `pei-i386` target, so
llvm-readobj is the reader used throughout.)

### M1 check: it actually runs

```
scp .obj/t/win32/m1exit.exe vps:~/win32-tests/
ssh vps 'cd ~/win32-tests && WINEPREFIX=/root/win32-tests/prefix WINEDEBUG=-all \
  wine m1exit.exe; echo "exit=$?"'
exit=42
```

That exercises the whole chain — MZ/PE headers, entry point, section table, the
import directory, the loader patching the IAT slot in `.rdata`, and the
absolute `call (__imp_ExitProcess)` in `.text` with no relocations — and
returns 42 to the shell, so the exit code arrives through `ExitProcess`.

### Emulator: wine on the VPS

`apt-get install wine wine32:i386` does not work on this VPS. `wine32:i386`
needs `libwine:i386` → `libgphoto2-6t64:i386` → `libgd3:i386`, and the amd64
`libgd3` on this machine comes from the ondrej/php PPA at
`2.3.3-13+ubuntu24.04.1+deb.sury.org+1`, which has no i386 build. Because
`libgd3` is `Multi-Arch: same`, apt then refuses the i386 copy:

```
The following packages have unmet dependencies:
 libgphoto2-6t64:i386 : Depends: libgd3:i386 (>= 2.1.0~alpha~) but it is not going to be installed
E: Unable to correct problems, you have held broken packages.
```

Rather than downgrade the box's libgd3/php, wine was installed as an
unprivileged static build with new-wow64 support (no i386 system packages at
all), in `~/win32-tests`:

```
cd ~/win32-tests
curl -sSL -O https://github.com/Kron4ek/Wine-Builds/releases/download/11.23/wine-11.23-amd64.tar.xz
tar xf wine-11.23-amd64.tar.xz
./wine-11.23-amd64/bin/wine --version   # wine-11.23
```

Tests run as:

```
WINEPREFIX=/root/win32-tests/prefix WINEDEBUG=-all \
  /root/win32-tests/wine-11.23-amd64/bin/wine <program>.exe
```

No display is needed (console subsystem); wine prints a FreeType warning
because the static build has no font library, which is cosmetic for console
programs.

## M2 — the plat/win32 platform

Files:

```
plat/win32/descr                the platform description (be, as, led, cv)
plat/win32/build.py             build wiring: i386 as + ncg, plat libs, boot
plat/win32/boot.s               entry point, argv marshalling, EXIT and BRK
plat/win32/README               what the target is and what it is not
plat/win32/include/ack/plat.h   no O_TEXT/O_BINARY, no termios
plat/win32/include/sys/types.h  pid_t/mode_t/time_t, needed by the C headers
plat/win32/libsys/build.py      the runtime library
plat/win32/libsys/win32.s       the __imp_ IAT slots and the kernel32 thunks
plat/win32/libsys/win32.h       their prototypes
plat/win32/libsys/handle.c      descriptor 0/1/2 to GetStdHandle
plat/win32/libsys/write.c       WriteFile
plat/win32/libsys/read.c        ReadFile
plat/win32/libsys/lseek.c       SetFilePointer (stdio needs it to link)
plat/win32/libsys/isatty.c      GetFileType == FILE_TYPE_CHAR
plat/win32/libsys/_exit.c       ExitProcess
plat/win32/libsys/sbrk.c        VirtualAlloc: reserve 64 MiB, commit in 64 KiB
plat/win32/libsys/initmain.c    GetCommandLineA to argc/argv
plat/win32/libsys/trapno.s      the EM trap numbers mach/i386/libem needs
```

descr: same ncg/assembler/led as linux386, with `ALIGN=-a0:0x1000 -a1:0x1000
-a2:0x1000 -a3:0x1000 -b0:0x401000` so that every ack segment lands on a
0x1000 boundary relative to the image base (apelod refuses anything else), and
`CPP_F=-D__WIN32__ -D_EM_LLSIZE={q}` (no `__unix`). The `cv` stage is
`{EM}/bin/apelod`.

boot.s gets nothing from the loader except a stack, so it calls
`__sys_initmain` (initmain.c), which splits GetCommandLineA() into argc/argv in
static storage and returns a pointer to `{argc, argv, envp}`; boot.s then
pushes environ, argv, argc and a dummy return argument, exactly as
plat/linux386/boot.s does, and jumps to `__m_a_i_n` (which comes from
`c-ansi.o`, i.e. libcc.ansi's head_ac.e). `EXIT` maps to `__exit` (ExitProcess)
and `BRK` to `_brk` (the string heap in mach/i386/libem/strhp.s grows through
it). envp is NULL: getenv() returns NULL.

The kernel32 calls go through `call (__imp_<name>)` in
plat/win32/libsys/win32.s. That file also holds the IAT slots themselves:

```
__imp_GetStdHandle:   .space 4
__imp_WriteFile:      .space 4
...
```

so apelod finds them in the symbol table and builds the import directory.

### The calling-convention trap in the thunks

The first version of the thunks was a tail jump:

```
_k32_WriteFile:
	jmp (__imp_WriteFile)
```

That is wrong, and a `printf` program proved it. ACK's C compiler cleans the
arguments after a call (like cdecl), while Win32 stdcall functions pop them
themselves, so a tail jump pops every argument twice: the C caller's
`add esp, n` then eats n bytes of its own frame. The observed failure,

```
WINEDEBUG=-all wine argtest.exe hello "two words" 3
Unhandled exception: page fault on write access to 0x0040110e in wow64 32-bit code (0x004012d9)
=>0 0x004012d9 in argtest (+0x12d9)
```

was `orl $0x20, 8(%esi)` in `__flushbuf` with ESI holding a return address
(0x401106) instead of the FILE*, because `isatty()`'s frame had already been
shifted by four bytes. The fix: each thunk pushes a copy of its arguments and
calls the real function with the copy, so stdcall pops the copy and the
caller's arguments are still there when the thunk returns:

```
_k32_WriteFile:                 ! (handle, buffer, count, written, overlapped)
	push 20(esp)
	push 20(esp)
	push 20(esp)
	push 20(esp)
	push 20(esp)
	call (__imp_WriteFile)
	ret
```

Each push moves the stack down by four and the next argument is four bytes
higher, so the displacement is the argument list size for every push, and the
return value in eax passes through untouched.

### M2 check

```
mkdir -p .obj/nat/tmp
sed 's/^PLATS = all$/PLATS = em44 linux386 msdos386 cpm win32/' Makefile > .obj/nat/Makefile
TMPDIR=$PWD/.obj/nat/tmp PYTHONPATH=/Users/christianstrobele/code/local/ack/.obj/python-deps \
  gmake -f .obj/nat/Makefile OBJ=.obj/nat PREFIX=$PWD/.obj/nat/staging LUA=lua \
  NINJA='ninja -j3' AB_SANDBOX=no +compiler plat/win32/+all
```

(Two things about this build: the ack build target is `plat/win32/+all`, with a
slash; and adding a header to plat/win32/include needs `touch
plat/win32/include/build.py` before the next build, otherwise the generated
ninja file still has the old file list and libc fails with "cannot open
include file sys/types.h". The first attempt failed exactly that way.)

`ret42.c`:

```
int main(int argc, char** argv) { return 42; }
```

```
$ACKDIR/bin/ack -mwin32 .obj/t/win32/ret42.c -o .obj/t/win32/ret42w.out
scp .obj/t/win32/ret42w.out vps:~/win32-tests/ret42.exe
ssh vps 'cd ~/win32-tests && WINEPREFIX=/root/win32-tests/prefix WINEDEBUG=-all \
  ./wine-11.23-amd64/bin/wine ret42.exe 2>/dev/null; echo "exit=$?"'
exit=42
```

`argtest.c` (printf, argv, a computed value):

```
#include <stdio.h>

int main(int argc, char** argv)
{
	int i;

	printf("argc=%d\n", argc);
	for (i = 0; i < argc; i++)
		printf("argv[%d]=%s\n", i, argv[i]);
	printf("sum=%d\n", 1 + 2 + 3);
	return 7;
}
```

```
ssh vps 'cd ~/win32-tests && WINEPREFIX=/root/win32-tests/prefix WINEDEBUG=-all \
  ./wine-11.23-amd64/bin/wine argtest.exe hello "two words" 3 2>/dev/null; echo "exit=$?"'
argc=4
argv[0]=Z:\root\win32-tests\argtest.exe
argv[1]=hello
argv[2]=two words
argv[3]=3
sum=6
exit=7
```

So GetCommandLineA splitting (including a quoted argument with a space),
printf through WriteFile, and the exit code through ExitProcess all work.

The other i386 targets still link the same program after the changes:

```
$ACKDIR/bin/ack -mlinux386 .obj/t/win32/ret42.c -o .obj/t/win32/ret42l.out   # OK
$ACKDIR/bin/ack -mmsdos386 .obj/t/win32/ret42.c -o .obj/t/win32/ret42d.exe   # OK
```

### M2 follow-ups: what Pascal, Modula-2 and malloc needed

The C programs worked, but the language runtimes and a heap test found six
gaps, all now closed:

1. **`hol0`** (Pascal). Every Pascal statement references the EM line-number
   pair `hol0`; plat/linux/libsys/_hol0.s provides it, and win32 now has the
   same file (8 bytes in .bss, defined as both `hol0` and `.hol0`).

2. **`_close`, `_open`, `_creat`** (Pascal and Modula-2). libpascal's cls.o
   and opn.o close and open files, and libm2's Streams.o (behind InOut) opens
   one, so even a Modula-2 `WriteString` needs them. `close()` is CloseHandle
   (a no-op for descriptors 0 to 2), and `open()`/`creat()` are CreateFileA:
   the access mode becomes GENERIC_READ/GENERIC_WRITE, O_CREAT becomes
   OPEN_ALWAYS or CREATE_ALWAYS with O_TRUNC, O_TRUNC alone becomes
   TRUNCATE_EXISTING, and O_APPEND seeks to the end. There is no descriptor
   table: a descriptor above 2 *is* the handle, which is safe because Windows
   handle values are multiples of four and never 0, 1 or 2.

3. **`_getpid`** (Modula-2's random.o and libc's mktemp): GetCurrentProcessId.

4. **`signal`/`kill`** (libm2). catch.c installs a handler for every Unix
   signal and, on a trap, redelivers it with kill(). Windows has no Unix
   signals to install handlers for, so instead of stubs that pretend, the
   platform's CPP_F passes `-DACKCONF_M2_UNIX_SIGNALS=0`, which removes that
   path (init.c and catch.c are both written to be compiled without it).
   (plat.h cannot do it: catch.c and init.c only include <ack/plat.h> when
   `__ACK` is defined, and ACK's preprocessor does not define it.)

5. **`ECASE` undefined when linking Pascal** although trapno.o defines it.
   led searches an archive once: libc's setlocale.o is only pulled in late,
   it needs `.csa4` from libem.a, and csa4.o in turn refers to the trap
   numbers in libsys.a, which led had already passed (listing libsys.a twice
   did not help). The trap numbers now live in boot.s, which is linked
   unconditionally; plat/win32/libsys/trapno.s is gone. This is the same
   ordering problem that plat/msdos386/descr works around by naming libem.a
   twice, so the tail lists libem.a twice here as well.

6. **The first `sbrk()` always failed.** `commit_to(used + 1)` was called
   before the heap was reserved, so on the first call `used` was NULL and
   `1 < heap` looked like an out-of-range request. A heap test showed it:

   ```
   em44  reference: smallest=0 largest=100 middle=50 / sum=10009 / big[0]=x big[99999]=x / realloc kept v[0]=0 v[399]=4242
   win32 under wine: malloc failed                                     (exit 1)
   ```

   and a debug program (`dbg/va.c` calling `sbrk(0)`, `sbrk(4096)` and
   `malloc(16)`) showed `sbrk(0) = 0xffffffff` -- failure -- while the second
   call succeeded. Reservation is now a separate `ensure_heap()` and
   `commit_to()` only walks a reserved heap. After the fix the same program
   prints

   ```
   sbrk(0) = 0x7d0000
   sbrk(4096) = 0x7d0408
   wrote xy
   malloc(16) = 0x7d15f8
   ```

   (`sbrk(4096)` is 8 bytes past the base because the `printf` before it had
   already taken its stdio buffer from the heap.)

The image of a real program now imports eleven kernel32 functions, as
llvm-readobj sees them:

```
  Section { Name: .text (2E 74 65 78 74 00 00 00)  VirtualSize: 0x4000  VirtualAddress: 0x1000 ... }
  Section { Name: .rdata ... VirtualAddress: 0x5000 }
  Section { Name: .data  ... VirtualAddress: 0x6000 }
  Section { Name: .bss   ... VirtualSize: 0x2000  VirtualAddress: 0x7000  RawDataSize: 0 }
  Section { Name: .idata ... VirtualSize: 0x110   VirtualAddress: 0x9000 }
  Name: kernel32.dll
  Symbol: GetStdHandle (0)
  Symbol: WriteFile (0)
  Symbol: ReadFile (0)
  Symbol: ExitProcess (0)
  Symbol: VirtualAlloc (0)
  Symbol: GetCommandLineA (0)
  Symbol: GetFileType (0)
  Symbol: SetFilePointer (0)
  Symbol: CloseHandle (0)
  Symbol: CreateFileA (0)
  Symbol: GetCurrentProcessId (0)
```

(Truncated fields are marked "..." here; the full dumps are in the M3 section
below, produced by
`llvm-readobj --coff-imports --sections .obj/t/win32/exe/hello48.exe`.)

## M3 — running the programs under wine

The target qualification kit has not landed on origin/main (it is on
`origin/feat/target-qualification-kit`), so these are my own programs, kept in
`tests/win32/programs/` with the runner `tests/win32/check.sh`:

| program | language | what it exercises |
| --- | --- | --- |
| `hello42.c` | C | printf, `return 42` |
| `hello48.c` | C | printf with an argument, `return 48` |
| `fib.c` | C | loops, recursion, function calls, printf |
| `arrays.c` | C | local arrays, 2D arrays, char arrays, strcpy/strcat/strlen |
| `structs.c` | C | structs, pointer to struct, array of structs, nested struct |
| `printfmt.c` | C | %d %u %ld %lu %x %X %o %c %s, widths, precision, printf's return |
| `argv.c` | C | argc/argv, exit status = argc |
| `exitcode.c` | C | exit(), fprintf(stderr, ...) |
| `echo.c` | C | read()/write() on redirected handles |
| `heap.c` | C | malloc, qsort, realloc, free (sbrk through VirtualAlloc) |
| `hello.p` | Pascal | writeln of strings and integers, a `packed array` of char |
| `hellom.mod` | Modula-2 | InOut WriteString/WriteInt |

How the check works: each program is built twice, `-mem44` and `-mwin32`. The
em44 image is run through `em_int` on the Mac and its standard output,
standard error and exit status are the reference. The win32 image is run under
wine and compared with the reference; `--wine` supplies the wine command.
Without `--wine` the script only builds, which is what CI does.

### Result: 12 of 12 programs match the em44 reference

```
sh tests/win32/check.sh .obj/nat/staging \
  --wine /root/win32-tests/wine-11.23-amd64/bin/wine
pass  argv (exit 4)
pass  arrays (exit 0)
pass  echo (exit 0)
pass  exitcode (exit 0)
pass  fib (exit 0)
pass  heap (exit 0)
pass  hello (exit 0)          <- Pascal
pass  hello42 (exit 42)
pass  hello48 (exit 48)
pass  hellom (exit 0)         <- Modula-2
pass  printfmt (exit 0)
pass  structs (exit 0)
win32 check: /root/win32-tests/wine-11.23-amd64/bin/wine ok
```

That run was on the VPS, with wine 11.23; the same script with
`.obj/nat/staging` and no `--wine` on the Mac prints `built <name>` for all
twelve.

Some of that output, for the record (identical in both runs):

```
$ wine hello48.exe ; echo $?
Hello from C on win32, 48.
48
$ wine printfmt.exe
-1234 4294967295 123456789 305419896
ff FF 10 A str
[   42][42   ][00042][   ab][ab   ]
[abc][     abc]
counted
that line had 8 characters
buf=0123456789
$ wine hello.exe            # Pascal
Hello from Pascal on win32
sum 1..10 = 55
string = pascal00
$ wine hellom.exe           # Modula-2
Hello from Modula-2 on win32
sum 1..10 = 55
$ wine heap.exe
smallest=0 largest=100 middle=50
sum=10009
big[0]=x big[99999]=x
realloc kept v[0]=0 v[399]=4242
```

(The one failure on the first run was `argv`, and only in stderr: the first
wine start of a session wrote `wineboot`, `wineusb` and `winemenubuilder`
diagnostics there. check.sh now exports `WINEDEBUG=-all` for the wine run, so
wine's own messages stay out of the comparison; the program's stderr, as in
`exitcode.c`, is still compared.)

### Exit codes, standard input, and the reader again

```
$ wine exitcode.exe 3 ; echo $?          ->  exiting with 3        / 3
$ wine exitcode.exe 42 ; echo $?         ->  exiting with 42       / 42
$ wine echo.exe < stdin.txt              ->  the input, then "echo: 44 bytes"
$ cat stdin.txt | wine echo.exe          ->  the same, 44 bytes
```

So ReadFile works on a redirect from a file *and* from a pipe, and the byte
count is right (two 21-byte lines plus one byte each = 44).

`objdump -x` (GNU binutils on the VPS) on a real program:

```
.obj/win32-smoke.exe:     file format pei-i386
MajorSubsystemVersion	4
MinorSubsystemVersion	0
Subsystem		00000003	(Windows CUI)
```

Sizes, as built here: a C program is 25872 bytes, the Pascal one 13584, the
Modula-2 one 29968. Most of that is the 0x1000-per-section padding and the
runtime.

### Independent build: Linux host, same results

To show the result does not depend on this Mac, the same tree was built on the
VPS (Ubuntu 24.04 x86_64, gcc 13) with

```
sed 's/^PLATS = all$/PLATS = em44 win32/' Makefile > .obj/Makefile
TMPDIR=$PWD/.obj/tmp PYTHONPATH=$PWD/.obj/python-deps \
  gmake -f .obj/Makefile OBJ=.obj PREFIX=$PWD/.obj/staging LUA=lua \
  NINJA='ninja -j2' AB_SANDBOX=no +compiler
```

(2224 steps, no failures, nothing extra installed: the box already had gcc,
gmake, ninja, lua, bison, flex, pkg-config and libconfig) and then

```
WINEPREFIX=/root/win32-tests/prefix sh tests/win32/check.sh .obj/staging \
  --wine /root/win32-tests/wine-11.23-amd64/bin/wine
```

which printed the same twelve `pass` lines and `win32 check: ... ok`. The
compiler, the runtime and the writer are host-independent, and the PE images
are the same shape from both hosts.

### The committed tree builds by itself

Last check: a pristine copy of the tree as committed (no untracked helper
files) builds and passes.

```
mkdir -p .obj/clean && git archive HEAD | tar -x -C .obj/clean
sed 's/^PLATS = all$/PLATS = em44 win32/' .obj/clean/Makefile > .obj/clean/M && mv .obj/clean/M .obj/clean/Makefile
cd .obj/clean && mkdir -p .obj/tmp
TMPDIR=$PWD/.obj/tmp PYTHONPATH=<libconf dir> gmake -f Makefile OBJ=.obj \
  PREFIX=$PWD/.obj/staging LUA=lua NINJA='ninja -j3' AB_SANDBOX=no +compiler
   -> 2224 steps, no failures
sh .obj/clean/tests/win32/check.sh .obj/clean/.obj/staging
   -> built argv ... built structs / "win32 check: build ok"
```

and the twelve images from that fresh build, run under wine on the VPS,
print the same twelve `pass` lines.

### CI

`.github/workflows/ccpp.yml` gets one cheap step after `make`, which builds one
program that returns 42, requires `objdump -x` to recognise the file as
`pei-i386`, and runs it under wine only if the runner happens to have wine:

```
    - name: Check win32 PE output
      run: |
        set -e
        printf 'int main(void) { return 42; }\n' > .obj/win32-smoke.c
        ACKDIR=$PWD/.obj/staging .obj/staging/bin/ack -mwin32 .obj/win32-smoke.c -o .obj/win32-smoke.exe
        objdump -x .obj/win32-smoke.exe | grep -q 'pei-i386'
        if command -v wine >/dev/null 2>&1; then
          code=0
          WINEDEBUG=-all wine .obj/win32-smoke.exe || code=$?
          test "$code" = 42
        else
          echo "wine is not installed on this runner; checked the PE headers only"
        fi
```

Both branches were exercised here: the objdump pipeline and the wine run
(exit code 42) on the VPS, and the "no wine" branch is what a stock runner
takes. Building all platforms (`make`, which is what CI runs) also builds
win32 now, because plat/*/build.py is discovered automatically.

### One more program: floating point

Not part of the twelve (the target matrix asks for no `real` until a soft-float
runtime is qualified), but worth knowing whether the 80387 path works:

```
$ cat float.c
int main(void) { float f = 1.5f; double d = f * 2.25; printf("f=%f d=%f\n", f, d); ... }
em44 (em_int):   f=1.500000 d=3.375000 / sum=3.500000
win32 (wine):    f=1.500000 d=3.375000 / sum=3.500000     exit=0
```

So hardware floating point works here, exactly as on linux386, and like there
it needs an FPU. There is no soft-float runtime, so a target without one
(e.g. a 386SX) would fault.

## M4 — what a real Windows run needs, and the way to win64

Everything above ran under wine 11.23 (reported as Windows 10 32-bit-on-wow64)
on the VPS. **Nothing has run on a real Windows machine.** What follows
separates what is verified from what is expected and should be checked once
there is one.

### What the image does right

- It imports only `kernel32.dll`. There is no C runtime dependency at all, so
  no `vcruntime140.dll`/`msvcr100.dll` class of failure, and no DLL search
  order problem: the image is self-contained apart from kernel32.
- The header layout is the ordinary one: MZ header with `e_lfanew` 0x80, PE
  signature, one file header, one PE32 optional header, five section headers,
  `SizeOfHeaders` 0x400, `SectionAlignment` 0x1000 with `FileAlignment` 0x200
  (legal, and what modern linkers emit), subsystem 3 (console), subsystem
  version 4.0.
- `CheckSum` 0 is fine for a user-mode image (Windows only requires it for
  kernel-mode and boot-time images).
- `IMAGE_FILE_RELOCS_STRIPPED` with `ImageBase` 0x400000 is how a fixed-base
  32-bit EXE has always looked; the loader either puts it at 0x400000 or
  refuses to load it, and 0x400000 is free in a normal process.
- Wine agrees with all of the above, including `objdump -x` reading the file
  as `pei-i386` with `Subsystem 00000003 (Windows CUI)`.

### What to check on a real Windows machine, in order of risk

1. **Newline handling on a *console* handle.** All our tests wrote to a pipe or
   a file. A console handle goes through the console's processed output, where
   LF moves down a line and, with the default console mode (newline auto-return
   enabled), also returns to column 0 -- so our LF-only output should be fine,
   but that is the first thing to look at. A parent that sets
   `DISABLE_NEWLINE_AUTO_RETURN` would turn every printf into a staircase, and
   the fix would be to translate `\n` to `\r\n` in `write()` for console
   handles.
2. **Text read from the console.** `ReadFile` on a console handle is
   line-edited: pressing Enter yields `\r\n` there, while a file or a pipe
   yields `\n`. So a program using `getchar()` interactively would see the
   carriage return. This port has no O_TEXT/O_BINARY translation (the ACK way
   of handling it, see `ack/plat.h`), so it would need either the translation
   flag or CR stripping in `read()`.
3. **Code page.** We write bytes; the console interprets them in its output
   code page (usually an OEM one, 437/850/…), so non-ASCII text comes out
   mangled. A program that needs accented or non-Latin text would want
   `SetConsoleOutputCP(65001)` plus UTF-8, or `WriteConsoleA`/`WriteConsoleW`.
   Wine was permissive here (it converts UTF-8), which is exactly why this has
   to be checked on Windows.
4. **No console.** `GetStdHandle` can return NULL (a GUI-less process started
   detached, or one that called `FreeConsole`); `write()` then returns -1 and
   printf does nothing, while the exit code still works. That is a reasonable
   degradation but it is untested there.
5. **Ctrl-C / Ctrl-Break.** No `SetConsoleCtrlHandler` is installed, so the
   default action (terminate the process) applies. Fine for a console program,
   but a program cannot clean up after Ctrl-C.
6. **argv rules.** `initmain.c` splits the command line in the simple way:
   spaces and tabs separate, double quotes group. It does not implement the
   backslash-escape rules of `CommandLineToArgvW` (`a\"b`), it truncates the
   line at 4096 bytes, and it stops at 128 arguments. `argv[0]` is the program
   path exactly as `cmd.exe` passed it.
7. **Environment.** `envp` is NULL, so `getenv()` returns NULL. Adding
   `GetEnvironmentStringsA` to `initmain.c` is a small, isolated change.
8. **errno.** `write`, `read`, `open`, `lseek` return -1 on failure but do not
   set `errno`; mapping `GetLastError()` would need a table of the few codes
   that matter (`ERROR_FILE_NOT_FOUND`, `ERROR_ACCESS_DENIED`, …).
9. **Paths.** `CreateFileA` takes the ANSI code page, so paths outside it need
   `CreateFileW`. Long paths (`\\?\`) and UNC paths work as they do for any
   Win32 program.
10. **Signing and SmartScreen.** An unsigned EXE downloaded from the internet
    gets a SmartScreen warning; local files don't. Not a correctness issue.
11. **Debugging.** The image has no COFF symbol table and no PDB, so a Windows
    debugger shows addresses only. A `.debug` section or a PDB writer would be
    the next step (`apelod` knows the symbol table already).
12. **Nothing runs on DOS.** The DOS stub is the classic message, but it is
    hand-assembled here and only `e_lfanew` matters to Windows; a real DOS
    would need the stub's `_TEXT` segment and stack to be right, which they are
    not guaranteed to be.

### The other restrictions of the port, as they stand

- No POSIX surface beyond `read`, `write`, `open`, `creat`, `close`, `lseek`,
  `isatty`, `getpid`, `sbrk`/`brk`, `_exit`. No `stat`, no directories, no
  `unlink`, no `fork`/`exec`, no `signal`, no sockets, no threads, no `time`.
  A program that calls them does not link -- a link error, not a wrong answer.
- Heap: 64 MiB per program (the reserved range), committed in 64 KiB chunks,
  never released.
- No clock, so `time()`/`clock()` are unavailable (libc's emulated `time()`
  needs `gettimeofday`).
- 4-byte words and pointers (EM44), so `long` is 32 bits; `long long` works
  because `{q}=8` and `{qa}=4`.

### The way to win64 (PLAN T-X64)

win32 needed no new backend: the i386 ncg already existed and only the writer
and the platform were new. win64 is different -- it cannot be done by extending
`apelod` alone, because the whole machine model changes:

1. **The wide model first.** PLAN P2-3 (W64-2/W64-3) has to land: 64-bit words
   and pointers, the EM06 pilot, 8-byte relocations and a versioned object
   format, with EM22/24/44 layouts preserved. Today every ack object, `led`
   and the i386 ncg produce 4-byte words and 4-byte pointers; PE32+ needs
   8-byte pointers and 64-bit addressing.
2. **The x86-64 backend.** T-X64 is a *new* `mcg` backend (the guide in
   `doc/MCG-BACKEND-GUIDE.md`, following `mach/powerpc/mcg` and `mach/mips/mcg`),
   together with a 64-bit assembler and the RIP-relative relocation kinds from
   T-S3. That backend serves linux64 (ELF64), win64 (PE32+) and osx64 (Mach-O).
3. **A PE32+ writer.** `apelod` is nearly the right shape: optional header
   magic 0x20B (240 bytes instead of 224), `Machine` 0x8664, `ImageBase`
   0x140000000, and `IAT_ENTRY_SIZE` 8 instead of 4 -- which also means the
   platform declares `__imp_X: .space 8` and the thunks are `call (__imp_X)`
   through an 8-byte slot. The discovery of imports from `__imp_` symbols, the
   `.idata` construction and the fixed-base/no-relocation policy carry over
   unchanged.
4. **Nothing `.pdata`/`.xdata` yet.** Windows x64 unwinding needs unwind data
   per function (SEH, debuggers, `RtlUnwind`); a leaf-function program can
   often run without it, but a real port should emit `.pdata`/`.xdata`, which
   means the backend has to report frame layout.
5. **The calling convention gets *simpler*.** Win64 has no stdcall/callee
   cleanup: the caller cleans, so the thunk problem in this port disappears (a
   plain `jmp` would do). What does not disappear is that arguments arrive in
   RCX/RDX/R8/R9 with 32 bytes of shadow space, whereas the SysV x64 ABI used
   for linux64 uses RDI/RSI/RDX/RCX/R8/R9. So the backend needs a per-target
   ABI choice, or the platform needs register-shuffling thunks.
6. **Testing.** wine64 for the routine work, plus a real Windows x64 machine
   for the console and code-page questions above; the same `tests/win32`
   programs can be reused if the runner learns a second platform name
   (`check.sh` currently hard-codes `-mwin32` and `-mem44`).

Realistically the order is: wide model (P2-3), then T-X64's backend, then a
PE32+ writer (a day's work on top of `apelod`), then the console platform
again. T-A64 (AArch64) shares the wide model and the same output-writer
question, with Mach-O and ELF64 instead.

## Open problems

- Nothing has been run on real Windows; the console, code page, text-mode and
  argv-escape questions in M4 are the open items there.
- No environment (`envp` NULL), no errno from `GetLastError`, no `stat`/`time`.
- Soft float: absent, so an FPU-less x86 is unsupported for `real` (the same
  restriction as linux386).
- The one-pass archive behaviour of `led` is worked around twice (trap numbers
  in `boot.o`, `libem.a` named twice) rather than fixed; a platform that needs
  a third pass would trip over it again.
- win64 waits on the wide model and a new backend (PLAN T-X64), as above.

