# Combined driver and runner check

The heads of [#156](https://github.com/CrispStrobe/ack/pull/156),
[#165](https://github.com/CrispStrobe/ack/pull/165) and
[#166](https://github.com/CrispStrobe/ack/pull/166) combined without conflicts
on main `1f76d460`. Their combined source tree is
`8b5f93208f4c2d9b2d229b912329cfb04c6c6198`. This evidence branch keeps their
commit histories together. Each PR tracks its hosted qualification.

All 42 checks in the combined `tests/wasm/external-em.mjs` passed under Node.
They exercised both optimization levels, compiler/runner interfaces, native byte
comparisons, mixed C/EM calls, budget exhaustion and subsequent runner reuse.
With a budget of 815 the runtime-linked fixture stopped at EM byte offset 310.
With 816 instructions it exited normally with status 42. Native and Wasm agreed.

The Wasm driver and native SDK were built from the #165 code, the native and
Wasm interpreters from the #166 code, and the JavaScript adapters came from
the combined tree. The remaining Wasm compiler stages and packaged runtime
libraries came from retained package `ef95f1f1`. `composition.json` records
the component hashes and `external-em.json` contains the observations. The
i51-specific results are in the [five-board execution report](https://github.com/CrispStrobe/ack/blob/7d3a5ced1a17f87c8291cf0b4e2f2dde2e3f83a1/doc/audit/2026-12-04/i51-round-six/README.md).
