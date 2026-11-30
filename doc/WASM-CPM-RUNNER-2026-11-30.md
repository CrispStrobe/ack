# CP/M execution in WebAssembly — 2026-11-30

This continuation adds a separately qualified application-execution route to
Lane E's four-language browser compiler. The existing compiler emits Intel
8080 CP/M `.COM` files; the new worker hosts ACK's existing CPU and BIOS/BDOS
implementation so those files can run locally in Node and browser applications.
It does not generate WebAssembly application code or add a Z80 CPU.

## Starting source and parallel work

The starting source is offline continuation PR #55 at
`987dd0ae17e822c0c008e650fd22dc87b67a7a66`. That branch already preserves the
recent compiler, documentation and 8051 work. The current runner work uses an
isolated checkout and a separate `codex/wasm-cpm-runner-20261130` branch while
the preceding offline qualification continues. Before final integration, the
latest main and predecessor branches must be reconciled and the resulting
source qualified. `main` and `default` are the existing integration branches;
there is no `master` branch.

## Scope and independent oracles

- Reuse `plat/cpm/emu`'s 8080 CPU, BIOS/BDOS implementation, file operations
  and project-owned BDOS startup image. Preserve native behavior unless a
  separately tested host adaptation is required.
- Create a fresh module, worker, console and private in-memory filesystem for
  every execution. Preserve raw bytes and return explicit exit status.
- Bound program/input/file sizes, instruction count, memory and output. A
  parent-side wall deadline and cancellation must also stop work inside a
  BIOS/BDOS routine that does not return to the CPU loop.
- Replay all 29 existing native-qualified fixtures and compare their output
  against the independent language-suite expectations. Include Node and the
  three desktop browser engines as separate measured hosts.
- Add independently specified 8080 controls for binary console I/O, files,
  resource exhaustion, invalid requests, isolation and cancellation/recovery.
- Expose an explicit Run action in the packaged editor after compilation.
  Keep the compiler API, download flow and offline installation compatible.

The CPU core is public domain with its original author notice; ACK's other
reused code and generated startup are distributed under the repository's
license. No external CP/M ROM is needed. CP/M floating-point support, arbitrary
CP/M/Z80 applications, mobile browsers and embedded webviews remain outside
this initial qualification.

## Delivery gate

Implementation and qualification are in progress. Incremental source
checkpoints are saved remotely. Completion requires a source-bound package,
retained output/control receipts, passing applicable CI, review of concurrent
changes, and conditional integration followed by a non-forced fast-forward of
the compatibility `default` branch. No untested host or pending workflow is a
pass.
