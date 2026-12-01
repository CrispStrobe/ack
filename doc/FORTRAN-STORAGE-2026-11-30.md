# Fortran runtime storage on constrained targets

## Measured failure and repair

The complete native build at `86b67feb` exposed a CP/M memory failure that the
earlier mixed staging did not show. The unchanged character/internal-I/O
fixture linked at both `-O0` and `-O1`, but startup printed `No room` before
executing Fortran. Its BSS ended at 65,295, fifteen bytes past the emulator's
BDOS entry at 65,280. The allocator's real ceiling is lower still: startup
reserves the CCP area and sets the heap ceiling to 63,226. No emulator limit
or startup check was relaxed.

Commit `d9c8e7dbe` replaces two fixed runtime reservations with bounded storage
allocated when needed:

- FORMAT instructions grow from eight entries as parsing requires them. The
  existing `SYLMX` limit of 300 instructions is unchanged. Growth copies only
  initialized storage within the previous allocation; failed allocation takes
  the existing out-of-space diagnostic. Quoted and Hollerith instructions
  obtain their slot after growth, avoiding a stale pointer into the old table.
- Unit records are allocated in stable pages of eight records, with a shorter
  final page. All unit IDs 0 through 99 remain valid. Standard units 0, 5 and 6
  share the first page. Inspection and operations on unopened units do not
  allocate pages unnecessarily. Failed user-operation allocations retain
  the IOSTAT/error handling path, and initialization failure is diagnosed.

The runtime retains its allocated FORMAT capacity and unit pages for process
lifetime, just as the old static records persisted. Records remain at stable
addresses. Allocation can still fail when a program exhausts its real target
memory; the 300-instruction and 100-unit limits are not promises that every
combination fits every board. The direct formatted-I/O unit check was also
corrected to reject unit 100, matching the existing exclusive `MXUNIT` bound.

## CP/M capacity and execution

| Quantity | Frozen combined baseline | Corrected runtime |
| --- | ---: | ---: |
| Linked program bytes | 57,659 | 58,323 |
| BSS bytes | 7,380 | 1,610 |
| BSS end address | 65,295 | 60,189 |
| Heap ceiling | 63,226 | 63,226 |
| Address space between BSS end and heap ceiling | −2,069 | 3,037 |
| Character/internal-I/O execution, O0/O1 | Startup refusal | Exact expected output |

On CP/M the fixed FORMAT and unit tables occupied 2,400 and 3,400 bytes.
Replacing their initial reservations saves 5,770 BSS bytes. The additional
code and constants occupy 664 bytes, leaving a net reduction of 5,106 bytes
in the static memory end address. The reported 3,037 bytes are initial address
space for heap growth, not a measured runtime free-byte count. The allocator
retains its 512-byte minimum break increment.

An intermediate FORMAT-only implementation cleared the startup overlap but
failed with the actual `format storage: out of free space` diagnostic. That
failure is preserved alongside the original startup refusal; it justified
adding unit paging rather than changing the supported fixture or memory limit.
The final character fixture remains byte-for-byte unchanged and completes
its concatenation, substring update, formatted internal write/read and console
success message.

## Qualification

All final native results are bound to `d9c8e7dbe` and the archived runtime/stage
hashes:

- **138/138 native Fortran cells:** Linux i386, m68k, MIPS and PowerPC; CP/M;
  EM22 and EMVM; STC12, STC15, STC89 and STC15W. Each route retains its original
  scoped fixtures and explicit STOP negative controls. This includes the
  complete original CP/M character/internal-I/O case at both optimization
  levels, rather than a reduced replacement.
- **1,023 host checks under AddressSanitizer and UndefinedBehaviorSanitizer:**
  initial and growth allocation failure; preserved old allocation on failure;
  quoted/Hollerith slot relocation; the exact 300-instruction limit and
  over-limit diagnostic; reuse after a large or invalid format; every unit ID;
  invalid IDs; zero initialization; lookup without allocation; and stable
  records across page allocation. A deliberately incorrect parsed-instruction
  expectation is rejected. LeakSanitizer is disabled because this executor
  cannot inspect processes under ptrace; the address and undefined checks
  remain enabled.
- **32 additional Linux CPU cells:** FORMAT growth and unit-page fixtures on
  all four Linux targets at O0/O1, each with a wrong-result control. They
  exercise a flat large format, internal read/write, return to a small format,
  quoted and Hollerith text, unit 0–99 inquiries, unit 99 file read/write,
  unit 98 scratch cleanup, by-file inquiry, and invalid unit 100. Exact stdout,
  STOP diagnostics, exits and remaining files are checked.

Reproduce the broad runtime suite with `scripts/test-fortran-runtime.py` and
the storage-specific gate with:

```sh
python3 scripts/test-fortran-storage.py --staging <native-staging> \
    --output <evidence-directory>
```

The [audit index](audit/2026-11-30/fortran-storage/index.json) contains compressed
before/intermediate/after receipts, the linked CP/M section measurements and
commands for rebuilding the sixteen changed/new runtime objects per target.
The private staging copied the frozen native compiler and replaced only its
Fortran archive members. The frozen root package and staging were not modified.
Fresh combined native/WASM qualification remains required after integration,
especially after later i51 register-allocation or stack-layout changes.
