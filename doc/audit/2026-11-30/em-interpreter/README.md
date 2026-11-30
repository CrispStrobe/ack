# Full EM interpreter and Algol 68 host qualification

The restored `util/int` runs actual linked EM load images on both a native
little-endian host and Emscripten wasm32. The final receipts contain **145
paired controls, or 290 interpreter executions**: 68 for EM 2/2, 71 for EM 4/4,
and six for the real Algol 68 compiler hosted by the EM 4/4 interpreter.
All passed. The two interpreter stages use the ordinary production Wasm link
flags, full memory/type checking, file handling, floating point, and argv.

## Evidence

`qualification.json` records source, executable, Wasm, compiler-image, and
initialization-image hashes. The three compressed JSON receipts retain every
case, command, expected result, warning classification, output hash, and
input snapshot. The compressed command databases retain the native and actual
Emscripten build commands. Gzip timestamps are zero for reproducibility.

| Receipt | Controls | Evidence |
| --- | ---: | --- |
| `em22.json.gz` | 68 | EM word 2 / pointer 2; historical C/Pascal examples, binary files and seeking, argv/environment, binary64 initializers, array instructions and rejection controls |
| `em44.json.gz` | 71 | Same controls at word 4 / pointer 4, plus unsigned array range and subtraction across signed endpoints |
| `algol68.json.gz` | 6 | Real compiler image, hello and complex source emission, syntax/type errors, missing initialization image and missing compiler image |

The standalone host commands are documented in `util/int/READ_ME`. Each Wasm
case uses a fresh worker with a 15-second deadline and bounded output; each
native process has the same deadline and a kill fallback. Qualification
inputs are hashed before execution and rechecked afterwards. The harness
removes its own previous outputs before running a case.

## Corrections established by the controls

The old decimal initializer accumulated fractional digits through repeated
floating operations. It misrounded even `3.375`, making an independently
computed exact value compare unequal. The restored parser validates the EM
syntax and converts the complete decimal once. It accepts the current EM
`inf`/`nan` interchange tokens, preserves their signs explicitly across the
native and Wasm C libraries, and still rejects other library syntax such as
hexadecimal floats, NaN payloads, and trailing junk. Raw binary64 byte controls
cover maximum finite, minimum normal, minimum subnormal, negative zero and
signed infinity/NaN, rather than relying on formatted floating output.

Array descriptors contain an unsigned `upper-lower` range. The old interpreter
compared the absolute index against that field. The repair compares a widened
`index-lower` difference, retaining the lower-bound check and the unsigned
range. Separate controls exercise SAR, LAR and AAR below and above arrays with
positive, negative and zero lower bounds. A deliberately incorrect result
oracle exits 71. EM 4/4 also tests the full unsigned range and differences
across both signed endpoints without host-width overflow.

The checked file/stdio fixture exposed two additional runtime defects. The EM
seek shim copied four words although its arguments are two words plus a
four-byte offset; this damaged an EM 4/4 frame. Unbounded `%s` formatting read
and decremented an unspecified precision. Both were corrected, and the final
controls reject the prior stack and undefined-value warnings.

## Actual Algol 68 compiler

The compiler image is 50,324 bytes, SHA-256
`b08691a70642e92bc8f592c4b4c46fad2659edc3998a0dcaadc92caabe5b7e6d`.
Its paired initialization image is 78,760 bytes, SHA-256
`1075ef402ff21c653e2ac01dfe30f8b0896fc3bac2e1d0e8ab8fefb8b4bb1bb9`.
These are byte-identical to the final QEMU-free bootstrap artifacts recorded
by the Algol restoration. The maintained bootstrap constructs the real
compiler; no prebuilt replacement or synthetic compiler output is involved.

The native and Wasm wrapper entries emit identical 361-byte hello compact EM
and identical 3,705-byte output for the arithmetic/array/closure/real source.
Their listings and complete interpreter logs also match. Syntax and type
errors return 1, preserve useful listings, and remain failures even if partial
compact EM exists. Missing initialization and compiler images return 1 with
normal diagnostics. The wrapper identifies a missing initialization file by
name and preserves the actual compiler's status for source errors.

Diagnostics remain visible. Warning 5 records the historical zero maximum-line
header. The frontend intentionally reinterprets integer/pointer variants during
raw-image relocation (43/47 with 62/64), and hashes a real lexeme through its
integer variant (63 in the real-literal fixture). The generic interpreter
controls also allow the optional terminal-query warning 11 and intentional
float-byte inspection warnings 42/63. The allowlists reject undefined values,
damaged stack frames, arithmetic failures, and unexpected traps; the evidence
was not obtained by disabling checking or silencing warnings.

## Scope

This establishes a real native/Wasm EM host and the actual Algol compiler
frontend. Target-program execution is qualified separately. The historical
EM 2/4 loader route remains unpromoted pending its own library and execution
controls. These tests do not claim every instruction, monitor call, native
host, terminal, process-creation service, or hardware target. In particular,
Wasm uses its host C library's real filesystem and process limitations; files,
argv and floating point are implemented by the full interpreter, without
dummy runtime helpers.
