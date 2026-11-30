# Four-language Wasm compiler continuation — 2026-11-30

## Scope

This continuation of Lane E adds Pascal, Modula-2 and ACK BASIC to the
existing ANSI-era C-to-CP/M worker package. All four languages use the
existing ACK driver, their own frontend and target runtime, and the shared
8080 backend/linker. The result remains a CP/M `.COM` executable.

The [starting inventory](audit/2026-11-30/wasm-languages/starting-inventory.json)
records the prior `main`/`default` heads, merged PRs #40 and #41, and the
incorporated PR #42 source. The source of those changes is preserved in the
working branch history.

## Implementation and regression contract

The package has twelve host modules and the matching CP/M startup objects,
libraries and Modula-2 definitions. The JavaScript facade accepts optional
`language`, infers it from source suffixes when omitted, preserves explicit
entrypoint order and rejects mixed-language requests or filename collisions.
Existing C requests remain valid. The [API guide](WASM.md#language-selection)
defines the exact request rules.

Thirteen fixed fixtures cover C source/header filename identity and multiple
translation units; Pascal strings, integers, nested procedures and sets;
Modula-2 recursion, nested procedures and separately compiled modules; and
BASIC integer loops, GOSUB and strings. Each runs at `-O0` and `-O1`. A
changed-source C cell checks instance isolation. Native, Node and Chromium
artifacts must agree byte for byte; every executable must return successfully
and print the independently specified output in the CP/M runner.

The API suite also checks invalid source, missing dependencies, linker
errors, cancellation, timeouts, byte ownership, independent clients, language
inference, invalid/mixed requests, and recovery after failure. Deliberately
wrong output and changed executable controls must be rejected.

The application harness loads the compiler from a nested static asset path,
uses the actual Compile/Cancel/Download UI, compares downloaded bytes with the
qualified native files, renders diagnostics as text, and repeats compilation
after errors, cancellation and page reload. Chromium, Firefox and WebKit are
separate required engine results. The harness permits only declared local
static requests.

## Repairs discovered by the new gates

### CP/M standard-stream close and failed BDOS file operations

Pascal and Modula-2 close their standard files during normal shutdown. The
CP/M runtime previously sent a console file-control block to BDOS as a disk
file. The emulator then dereferenced a missing host file handle. Correct
output followed by a crash is a failed execution check. The repair preserves
the console descriptor contract and handles missing-file operations without
crashing the host runner. Dedicated tests retain actual disk I/O controls.

### Pascal target file layout

The inherited default Pascal file-record allocation uses the compiler
host's `sizeof(struct file)`. A 64-bit native compiler and Wasm32 therefore
allocated different target storage. CP/M now supplies an explicit 1,024-byte
buffer contract through the existing platform flag, so allocation uses the
target's integer and pointer sizes. This is scoped to CP/M; other platform
defaults are not relabeled as qualified by this change.

### Logical source filenames

The worker now invokes the driver with request-relative source names in its
virtual working directory. Prefixing those names with `/work/` changed
Pascal's embedded filename and C's `__FILE__` relative to the same native
invocation. A nested-source/header fixture makes the C behavior explicit.

## Qualification

Qualification is in progress on this development checkpoint. Final source,
package, native/API, browser-embedding and CI identities will be recorded here
before promotion. Preliminary probes are not a completed qualification.

## Boundaries

The fixtures qualify integer/control-flow/string/console routes, not complete
language conformance. ACK BASIC is the historical BASIC-EM dialect. CP/M
floating-point execution, browser execution of generated CP/M programs,
additional compiler targets, disconnected startup, mobile browsers and
embedded webviews remain separate gates. Desktop Playwright WebKit is not
a claim about Safari or iOS. This work creates no release tag.
