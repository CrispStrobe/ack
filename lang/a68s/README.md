# Algol 68S in modern ACK

The historical Manchester Algol 68S implementation is built from its Pascal
sources using CPEM and the full EM interpreter. CPEM is a Pascal compiler;
the actual Algol compiler comprises nine separate generated Pascal modules.
The modern build runs both tools and all five paired initialization passes
as EM44 programs. No target CPU emulator, prebuilt compiler image or shell
subprocess is part of the installed frontend.

The native bootstrap currently requires the POSIX full EM host. Native
Windows builds explicitly skip EM44 and these Algol runtime recipes while
continuing to build their existing compiler targets. This host restriction
does not restrict the operating system running the separately built browser
or Node WebAssembly package.

The native `em_a68s44` entry and its WebAssembly equivalent execute the same
real EM load image. The required files are `lib/ack/em_a68s44.out` and
`lib/ack/em_a68s_init44`. Missing images and malformed input return failure.
Compiler diagnostics also include a source listing at the path passed by
the ACK driver. Source suffixes are `.8` and `.a68`.

The restored profile uses 4-byte words, integers and pointers and 8-byte
reals. Its runtime is generated as EM with explicit target field widths;
little- and big-endian runtime bitmap layouts are generated separately.
Compilation of a runtime and qualification of a complete language/platform
route remain distinct. The repository qualification catalog records which
targets have linked and which have actually executed with exact oracles.

The Algol runtime keeps the main frame and intermediate static-chain frames
on the real stack. The generated entry preserves the original C arguments,
then calls the Algol body with its complete metadata block. Global references
use a saved pointer to that actual frame. Transput enters real Pascal procedures
through ordinary calls. Checked EM44 and the four Linux CPUs have separate
source-bound execution evidence, including nested and returned procedures.
The frontend image and target archives must be rebuilt together after a change
to this internal frame ABI; the installed wrapper and init-file paths remain
unchanged.

Compiler initialization uses a scoped headerless allocator because the
original image format stores object bytes and relocation masks. This allocator
belongs only to the frontend and initialization programs. Ordinary Algol
target programs use the real historical Pascal allocation and collection
runtime. The startup adapter translates old external-file offsets into the
current Pascal file-pointer table.

For source-bound diagnostics and independent controls, run
`scripts/probe-a68-bootstrap.py --host em44 --full-frontend` with the native
staging tree, generated EM headers and full interpreter. Runtime execution
controls are in `scripts/probe-a68-runtime.py`. Their audit records document
the exact source, tool, artifact and output hashes for each qualification.

Original source copyright and license notices are preserved in each source
file. The historical implementation's background and portability notes
remain in `lang/a68s/README`.

## Word-2/pointer-4 model

The normal build also restores the historical 2/4 model for EM24 and Minix68k.
It rebuilds CPEM, all five initialization images, the complete frontend and
runtime using the measured 18-byte Pascal file header and the original
`12 113 19` selectors. It installs `em_a68s24`, `em_a68s24.out` and
`em_a68s_init24`; the ordinary `ack -mem24` and `ack -mminix68k` `.8`/`.a68`
routes select them through their word and pointer sizes. The EM24 bootstrap
uses the native full EM interpreter and requires no target CPU emulator.

The genuine EM24 execution qualification covers arithmetic, recursion, arrays,
strings, real numbers, nested lexical captures, external mathematics names
and transput with changed-input/expectation controls. Minix68k is separately
qualified for native compilation and linking; a Minix guest execution claim
requires its own runner. See `doc/A68-EM24-RUNTIME-2026-12-01.md` for the
source-bound private runtime evidence and its limitations.
