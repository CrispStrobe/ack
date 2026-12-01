# Normal Algol 68 build and installed Linux routes

The normal ACK build now generates CPEM, tailor, all five paired initialization
images, the nine-module Algol compiler, and its complete runtime from source.
The compiler bootstrap executes through the native full EM interpreter. QEMU
is used only to verify target executables.

## Build graph and installed artifacts

`lang/a68s/+all` installs the native wrapper, `lib/ack/em_a68s44.out`, and
`lib/ack/em_a68s_init44`. `lang/a68s/+all_<platform>` also installs the real
`share/ack/<platform>/liba68s.a`. The ordinary platform and `+compiler` targets
include those rules for the selected restored 4/4 platforms.

The new EM44 platform has a coherent descriptor, headers, selective archives,
end markers, C/Pascal startup and system runtime. Its `+bootstrap` target
deliberately excludes Algol so there is no frontend/library dependency cycle.
The compiler-only headerless allocator and external-file startup adapter are
maintained under `lang/a68s`; the probe commands call the same production
bootstrap implementation. Separate little- and big-endian runtime EM is
generated from the same historical Pascal modules and assembled normally
for each target.

The frontend now emits ACK's modern main entry directly. Empty data positions
receive explicit zero-length string initializers, preserving all byte offsets
while conforming to EM's prohibition on dangling or consecutive data labels.
The separately checked `em_ass` empty-string correction is a prerequisite.

The native full interpreter currently requires a POSIX host. Windows compiler
builds explicitly skip EM44 and these native Algol recipes and retain their
existing targets. Browser/Node WebAssembly availability is independent of
that native-build restriction.

## Verified installed routes

A fresh normal build selected Linux i386, Linux m68k, Linux PowerPC and EM44.
The bootstrap and EM44 runtime generation first passed the build system's
hermetic sandbox. The remaining cross-target build used `AB_SANDBOX=no`
after disposable per-command sandbox trees exhausted the workspace inode
quota; source, command, runtime and compiler inputs were retained.

The installed-driver gate passes **30/30 controls** on Linux i386, m68k and
PowerPC: **18 actual executions** and **12 malformed-source rejections**.
It uses ordinary `.8` and `.a68` inputs at O0 and O1, compiles and links
through the installed ACK driver, and checks all output bytes. The larger
program covers 18 arithmetic, recursive-procedure, array, string and real
results. The deliberately incorrect sum oracle reports exactly one failure.
Syntax and type errors reject with useful diagnostics and nonzero status.

The audit directory `doc/audit/2026-11-30/a68-normal-build/` binds the normal
bootstrap commands and input hashes, installed compiler/runtime artifact
hashes, and the complete installed-driver receipt. Darwin386, DarwinPPC and
MSDOS386 have additional final-artifact link evidence, with execution left
explicitly unclaimed without an operating-system runner.

## Remaining work

The checked EM44 target's Algol program runtime still needs a stack-compatible
initial-frame layout: its historical startup moves LB into the global data
area, which the interpreter correctly rejects. This is separate from the
ordinary Pascal image that hosts the real Algol frontend. The exact failing
execution is retained, and VM stack invariants remain enabled.

MIPS is progressing through independently tested SSA, initialization and HOL
backend repairs. The historical 2/4 profile has its own compiler, initialization
and runtime layout; it requires a separate complete bootstrap. No 2/2 profile
is inferred from the 4/4 evidence.
