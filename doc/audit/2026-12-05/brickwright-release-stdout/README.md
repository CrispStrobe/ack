# Local qualification of the Brickwright ACK archive for live Pascal-P5 output

On 5 December 2026 the general Wasm SDK was built from clean commit
[eda50e2a](https://github.com/CrispStrobe/ack/commit/eda50e2a5193153ba7ba59f1ef3ab9798e5ee55c)
on Debian Linux x86-64 with Emscripten 4.0.23. The extracted SDK qualified for
the live EM44 stdout contract used by [Brickwright Pascal-P5](https://github.com/CrispStrobe/brickwright/pull/2342).
The new release check compiles its guest using the same extracted SDK that
supplies the interpreter. These hashes identify this local build. A downstream
release pin uses the published archive and its manifest.

| Local artifact | Bytes | SHA-256 |
| --- | ---: | --- |
| General SDK, `ack-wasm.zip` | 13,658,428 | `eeefcf0bd60bedbff2bd66fe860c6aafd55c24c59dd2d0e8f405686580b29e3b` |
| General SDK manifest | 240,391 | `02e670679daed770a9eff40efb1547c49a9c5332a311413a128e7d3ea3133500` |
| General SDK build receipt | 1,046,303 | `f88e5f37292970cdb98d161edeec3af447e3afb1b47c75f7ce316bfee712734f` |
| Standalone Wasm runner | 116,319 | `d81147770cb0ecbdae41fe1fcd8d0ff78f20891aeb3574395065905f56584902` |
| Standalone Linux x86-64 runner | 203,991 | `58efe59bec11006ded7d917b9e4f8fb69c8e6b393f38b7e208a0006b99c5852b` |
| External-EM-only SDK | 1,412,927 | `5eeb8c0efde5b9cf248a7981bdd1ee4079f27c6fd1c196f0f106590f96024e38` |
| External-EM-only manifest | 33,552 | `1ec01b5a949f5f66a4a56067ee7d07f97d7b22cc5cef3938dfae6d637c91af1b` |

The general manifest covers 151 files plus the manifest, 23 compiler targets
and 60 stage modules. Its 9,871-file source inventory has SHA-256
`f47e2e4a973b8209cc70c0c926c0d0dada2610e735b8b55247fd255cdeb5df0d`.
The rebuilt interpreter module and binary match the [earlier targeted
build](../em-stdout-poll.json).

## General SDK

On Node 22.16.0 the [release package test](../../../../tests/wasm/brickwright-package.mjs)
verified every manifest entry before exercising the following programs.

| Check | Observed result |
| --- | --- |
| Live stdout then a busy loop | All 271 bytes, including the final partial line, reached the observer before cancellation. |
| Fast writes, overflow and recovery | All 9,009 bytes survived 22 notifications. The flood preserved stderr and exit 7. A five-byte budget delivered exactly the accepted prefix. |
| CP/M | C, Pascal, Modula-2 and BASIC each printed `ACK offline`. |
| MINIX68K | `execn` and `execnl` linked at both optimization levels. |
| i51 | Five profiles (mcs51, stc12, stc15, stc15w and stc89) returned zero over the emulated UART at both optimization levels. |

The [package test log](general-package.log) records each run. The
[general external EM replay](general-external-em.json) passed 42/42 checks using
the packaged compiler, native ACK oracle, PC86 emulator and QEMU Linux/i386.
The request contract passed 55/55 and the runtime library archive ordering
test passed for all 28 recipes.

The [standalone replay](standalone.json) compiled four guest images with the
general SDK and compared their full results on native Linux and four JS hosts.
The Node and browser runners each produced six successful runs, including two
freshly isolated runs of the EM44 fixture. Each browser created 12 dedicated
workers and issued zero external requests.

| JS host | Bytes observed before stopping the busy guest | Flood bytes | Flood notifications |
| --- | ---: | ---: | ---: |
| Node 22.16.0 | 271 | 9,009 | 19 |
| Chromium 151.0.7922.34 | 271 | 9,009 | 19 |
| Firefox 153.0 | 271 | 9,009 | 22 |
| WebKit 26.5 | 271 | 9,009 | 19 |

On the published general SDKs at `734ac299` and `d4a11b48`, the same live
observer timed out waiting for the first line of the spinning guest. The
GitHub digest of the latter archive was
`9276d9c70e0ec2837c4643e7d5b1e49d8f42886afd7e7a85069e186a0d1531fe`.

## P5 bootstrap

The native and Wasm compilers built from this candidate independently
compiled the pinned P5 upstream sources
(`f730c1c03de861dfcf1a88c7b320268c3a456bcc`) using Brickwright's
[source translation and bootstrap arguments](https://github.com/CrispStrobe/brickwright/tree/1bebfd37f5642aab47276eaf3c634b9ad7c17b5a/services/pascal-variants/p5).
Both outputs match the guest images produced by the published `734ac299` ACK
toolchain. This comparison used a temporary compiler SDK copy for the Wasm
bootstrap's default-optimization adapter.

| Guest | Bytes | Both compilers' SHA-256 |
| --- | ---: | --- |
| `pcom.em` | 76,209 | `c3f25d4de80cfcc0f5b0923ca8ef0d2c5ce3dd7ff1b36b23e82a495bd12a2d46` |
| `pint.em` | 99,724 | `986e238924f27beb525e139e55c51f565a1262b9a7cf8f82b501d942b4c78370` |

## External-EM-only release companion

The separate clean build used `python3 scripts/build-wasm.py --profile external-em`.
Its package check verified 55 archive entries, 39 runtime files, 16 virtual
compiler stage paths and six external-EM targets. The extracted archive passed
[all 34 execution and recovery checks](external-em-only.json) against its own
native staging tree, the pinned-source PC86 emulator and QEMU Linux/i386.
Both SDK manifests named the tested source revision and reported zero changed
paths. Both publication checksum lists verified locally with `sha256sum --strict
--check`. Source ancestry on the repository's main branch and publication by
the hosted release workflow remain separate steps.
