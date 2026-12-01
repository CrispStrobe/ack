# Modula-2 foreign I/O widths — 2026-12-01

## Result and scope

The installed Modula-2 runtime now passes 46 focused execution controls on the
real EM22, EM24 and EM44 interpreter models at `-O0` and `-O1`. The retained
previous compiler/runtime stage fails all 16 EM24 I/O controls while passing its
24 EM22/EM44 controls. A controlled replacement of only the Modula-2 frontend,
two interface definitions and three Modula-2 libraries also passes all 46.

These are component execution receipts. They do not establish that the combined
WebAssembly package has been rebuilt, or claim complete Modula-2 conformance.

## Defect and repair

`Unix.def` and `StripUnix.def` declared `read`/`write` counts as `CARDINAL` and
results as `INTEGER`. C's `size_t` and `ssize_t` follow the pointer width. On EM24
the former declarations pass and receive two bytes where the C ABI requires
four. The interpreter reports mixed stack information and oversized function
results; changing a comparison or suppressing a warning cannot repair that ABI.

`SYSTEM.SIZET` and `SYSTEM.SSIZET` now alias the existing unsigned and signed
integer types with the target pointer width. Equal integer/pointer models retain
`CARDINAL`/`INTEGER`; models with a pointer as wide as `LONGCARD`/`LONGINT` use
those types. An unsupported pointer width exposes neither alias, without
disabling unrelated `SYSTEM` facilities. Normal numeric conversions therefore
work for callers of the corrected foreign declarations. The shared `errno`
remains an `INTEGER`. No wrapper truncates counts or fabricates successful I/O.

The compiler implementation is in `lang/m2/comp/main.c`. Both foreign definition
modules use the aliases. Existing `Streams.mod` and `InOut` then work without
source changes after rebuilding their library against the correct declarations.

## Controls

`scripts/test-m2-io-widths.py` compiles the fixtures in `tests/m2-io-widths` against
an installed compiler and executes their output with the real EM interpreter.
It checks direct `Unix` and `StripUnix` reads/writes; 4,096-byte transfers on all
three models; 70,000-byte transfers on EM24/EM44; EOF, invalid descriptors and
shared `errno`; zero-length writes; a 3,000-byte buffered file round trip;
`InOut` input/output; and the widths and signedness of the new aliases.

Independent deliberately wrong byte expectations must produce the exact rejection
message and exit status 91. Successful cases must match exact stdout and file
contents. Interpreter messages are retained, and ABI corruption diagnostics
fail the gate. Existing storage-manager pointer/integer shadow warnings are not
represented as newly solved. Large transfer buffers are static; this gate does
not qualify large dynamic allocations on EM24.

| Installed component stage | EM22 | EM24 | EM44 | Total |
| --- | ---: | ---: | ---: | ---: |
| Retained before, aliases unavailable | 8/8 | 0/16 | 16/16 | 24/40 |
| Rebuilt after | 10/10 | 18/18 | 18/18 | 46/46 |
| Before plus six Modula-2 replacements | 10/10 | 18/18 | 18/18 | 46/46 |

## Evidence and reproduction

Complete receipts are saved with deterministic gzip timestamps in
`doc/audit/2026-12-01/m2-io-widths/{before,after,controlled}.json.gz`.
`index.json` gives the compressed/uncompressed SHA-256 digests and case counts.
`controlled-inputs.json` records the six replaced files and both hashes; all
146 other installed files are byte-identical to the retained before stage.

Each receipt records the commands, artifacts, output bytes, interpreter messages,
source hashes and installed compiler/runtime hashes. The checkout recorded by
the harness was `62316bfe1d94d8b66335065f7fa6ff3f8b17460c` with concurrent source
edits. In particular, the before receipt's source revision identifies the
current harness snapshot, not the historical source of its retained stage.
Its explicit installed-input hashes, and the controlled six-file comparison,
are the evidence for the before/after result.

```sh
python3 scripts/test-m2-io-widths.py \
  --staging /absolute/path/to/installed/ack \
  --runner /absolute/path/to/em_int \
  --output /absolute/path/to/fresh/qualification-directory
```

Use `--skip-aliases` only to reproduce the older installed compiler control.
All subprocesses are bounded; compiler/runtime and relevant source inputs must
remain unchanged for the duration of a run.
