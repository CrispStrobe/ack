# Algol 68: measured 2/2 and VideoCore boundaries

This is a source-bound continuation of the restored 4/4 routes. It does not add
an advertised language/platform pair. The probes execute the real Pascal tools,
emit actual target EM, and invoke the maintained native backends. They preserve
failures and do not replace unavailable operations with successful stubs.

## Genuine 2/2: first paired initialization now works

The full EM interpreter measured the maintained EM22 layout as pointer 2,
integer 2, long 4, double 8, and Pascal file-header 14 bytes. These measured
values, rather than the host C layout, supply the CPEM size file.

| Actual component | Result |
| --- | --- |
| CPEM built as an EM22 executable | 24,626 bytes of text; 10,220 bytes of static data |
| That CPEM compiling a small Pascal source, then executing its EM22 output | Passed with exact output |
| That CPEM parsing the larger first initialization source | Real heap-overflow exit 18 |
| EM44-hosted CPEM emitting the same genuine 2/2 target ABI | Passed; no load image was relabeled |
| First initialization program with an explicit 24 KiB arena | Executed twice successfully; text 10,844 bytes, static data 54,224 bytes |
| Raw dump contents | 15,992 bytes of globals and 1,600 bytes of allocated heap |
| Actual heap addresses in the two runs | 28,534 and 28,542 |
| Corrected comparator | Reconstructs both raw dumps exactly, including 136 relocated pointers |

The paired displacement is **8 bytes**. The initializer reserves `SZREAL`
versus `2*SZREAL` bytes before dumping. Although the 2/2 free-block header is
4 bytes, it rounds these two requests to 8 and 16 bytes. The historical
`HOFFSET=8` is correct for this profile.

One shared-source repair is included: `aem/cmpdum.p` previously declared its
file element `ADDRINT` as `LONG` for every EM profile. The true 2/2 dump writes
two-byte `INTEGER` elements. The old comparator consequently exits 11 with
`conversion error` when given the actual dumps. Its element type now matches
the selected profile: `INTEGER` for 2/2 and `LONG` for 2/4 and 4/4. Independent
reconstruction verifies both 2/2 dumps, and deliberately wrong pointer offsets
and omitted relocations are detected. Newly compiled 2/4 and 4/4 comparators
produce byte-identical first images to their existing real paired runs
(73,624 and 41,832 bytes respectively).

This establishes that the default 8 MiB compiler arena and the CPEM host heap
limit are **not** sufficient reasons to reject a 2/2 target. A larger host can
run CPEM while its size file describes a genuine 2/2 target. The first target
initializer itself fits and runs with a much smaller, explicitly measured
arena.

### Remaining 2/2 work

The original 2/2 frontend declaration branch still has `SIZIBBASE=999` and
`SIZLEBBASE=888`, and does not define `PARAMOFFSET`, `RGOFFSET` or `LOOPOFFSET`.
Compiling the actual tailored code emitter produces two undefined
`PARAMOFFSET` diagnostics. The historical runtime branch also specifies
`SZREAL=4` and `SZPROC=2`, whereas the frontend and maintained 2/2 target
descriptors require 8-byte reals and two-pointer procedure descriptors.
These are incomplete target-frame/layout definitions, not a source parser
availability problem.

The next coherent restoration step is to measure the real runtime record and
parameter layouts, complete that one 2/2 profile, run all five paired
initialization passes, and execute generated Algol under checked EM22. Only
then can the resulting runtime be linked for CP/M, the 8086 targets and the
individual 8051 parts to measure their actual final image limits. This probe
does not infer those target capacities from the compiler host's memory use.

## VideoCore: a precision and transput boundary

The maintained `plat/rpi/descr` uses four-byte C `float` and `double`. The
restored Algol 4/4 profile uses eight-byte `REAL`. Compiling its unmodified
runtime fails in `global.e` with `Error: No table entry for 24` (the EM integer
to floating conversion). This failure is recorded before trying a narrower
profile.

The historical runtime explicitly documents tailoring switches 43/44 for an
integer-only configuration. The probe applies those real switches and emits
every runtime unit through CPEM. It does not change the target descriptor or
relabel an eight-byte real as a four-byte value.

| Integer-only runtime result | Measured outcome |
| --- | --- |
| Actual compiled runtime objects, including the startup adapter | 114 of 120 |
| Backend rejects | `complex.e`, `random.e`, `trig.e`, `gett.e`, `putt.e`, `div.e` |
| Actual source fixtures emitted | Empty program, integer arithmetic, string output, nested/returned procedures |
| Final link controls | All eight O0/O1 cells reject; none is advertised as a runnable artifact |

Even the empty program's link needs `GETT`, `PUTT` and `_unlink`. The nested
fixture additionally needs `SUBFIXED` and `ERRORFIL` from the rejected
formatting unit. Removing unused floating-only archive members therefore
does not establish a complete integer route.

The remaining floating operations are concrete. Switch 44 removes floating
startup work in `global.p` and parts of integer formatting, but `putt.p` still
compiles `CONVR` and its real-valued selection in `SUBFIXED`; `gett.p` still
compiles the real/complex parsing path. `div.e` converts integer division to
an eight-byte real. An integer-only restoration must separate these paths,
retain working integer/string transput, and return real errors for unavailable
operations. The bare-metal target also needs an honest filesystem-error
implementation of `unlink`, following its other unavailable file operations.

A simple change of the frontend's `SZREAL` constant to 4 is also insufficient.
An actual CPEM compile of that candidate emitter reports three duplicate CASE
label errors: `NORMAL`, `LOADSTK` and `TWIST` assume that a REAL occupies a
different width from a word. A full REAL4 profile needs a consistent frontend,
initialization image, Pascal runtime and C-call ABI, plus validation of VC4
floating decomposition and conversion behavior. The backend currently has
single-register floating patterns, and its historical `fef` pattern emits
zeros; that source limitation must not be hidden by a successful link.

## Reproduction and retained evidence

`scripts/probe-a68-small-models.py` takes `--ackdir`, `--frontend`, `--runner`
and `--workdir`. Its frontend input is the completed EM44 bootstrap directory.
It rebuilds actual EM22 CPEM, measures the target layout, records both emitter
diagnostics, and builds/runs the first paired EM22 initialization with a
bounded heap. All child executions have time and output-size limits.

`scripts/probe-a68-rpi.py` takes the same four options. It uses the production
runtime source generator with the documented historical 43/44 switches,
records every successful or rejected object, and attempts the final links
against the compiled archive members. It installs nothing and makes no
physical Raspberry Pi execution claim.

Compressed receipts, raw paired dumps, the corrected image, relevant generated
EM, and the 2/4/4/4 comparator comparison replay are retained under
`doc/audit/2026-12-01/a68-remaining-models/`. `index.json` binds the tested
sources and evidence to their SHA-256 hashes. These results qualify a narrow
2/2 initialization repair and define the remaining work; they do not qualify
a complete Algol route for either remaining model.
