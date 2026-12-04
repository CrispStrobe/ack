# Local full-EM exact64 receipt

Qualified clean harness source:
`aa99ef23c00769e61d129bf07dd7128d670fbb5f`, tree
`f3899d173876a3b7665775b1c76758f702b06d90`.
Production tools were freshly built from
`b8b718df9f122c9fa2980d89003814f2c6f88793`; only tests and workflows changed
between that build source and the qualified checkpoint. The independently
built baseline is `5d761e53bfd296d1a7b65bbce55cebf550f1e4c2`.
`build-binding.json` retains both trees, the exact intervening path list,
production hashes, build command and host/compiler identity.

This local Linux LP64 receipt passes 343 parser cases and all 76 native
checks, with 36 runnable images across EM22/EM24/EM44. It includes exact old
failures, all nine legacy-reader transport passes, unchanged narrow-image
controls and deliberately wrong or unsupported operations. The normal
comparison programs check 456 independent Python integer expectations for
each of three models and three optimizer routes. Source identity is clean
and stable across the native run; all twelve tool executable hashes and all
36 runtime-image hashes were rechecked before archiving.

The initial environment interruption preceded these completed fresh builds.
The retained local 32-bit parser preflight failed to compile because 32-bit
libc headers were unavailable. It establishes no 32-bit semantic result.
Actual ELF32/ELF64 CI, native Mac/Windows and public Node/browser execution
are separate gates tracked in the [implementation report](../../../../EM64-VALUES-2026-12-03.md).
These files are qualification evidence, not a distributable SDK or release.

## Retained artifacts

- `native-qualification.json.gz`: losslessly compressed complete commands, statuses, output bytes,
  diagnostic text, source identities, tool hashes and exact integer oracles.
- `parser-qualification.json`: actual parser-source hash, host width, build
  command and all 343 expected/observed cases.
- `qualification-artifacts.tar.xz`: 283 verified members containing every
  generated native fixture/image/report, parser source/executable/report,
  current and baseline tools, source snapshots, build logs and the failed
  local 32-bit preflight. The original absolute paths in the raw reports are
  preserved; archive paths are listed separately in the inventory.
- `artifact-inventory.json`: SHA-256 and size for every archive member and
  the compressed archive itself.
- `independent-audit.json`: clean/stable-source checks, executable/image
  rehash counts and a full archive-member verification receipt.

Archive SHA-256:
`c3a9b12e8c3090f7a0dd6468bad019238001d6ad8cc1e95ea27bee18b44ab786`
(411,996 bytes).

## Reproduce

Build the six native tools in separate clean checkouts of the production and
baseline sources using the command in `build-binding.json`. Then, at the
qualified harness checkpoint, run:

```sh
python3 tests/wide-integers/initializer-unit.py \
  --require-long-bits 64 --output /absolute/fresh/parser
python3 tests/wide-integers/em64-values.py \
  --staging /absolute/current/.obj/staging \
  --baseline-staging /absolute/baseline/.obj/staging \
  --baseline-source /absolute/baseline \
  --output /absolute/fresh/native
```

The focused hosted workflow additionally builds actual 32-bit executables
and checks ELF class before running the same suite. The public Wasm harness
consumes images from its own current-source native build, validates package
source and image identities, then performs actual worker executions. Neither
that hosted package nor its execution results are inferred from this archive.
