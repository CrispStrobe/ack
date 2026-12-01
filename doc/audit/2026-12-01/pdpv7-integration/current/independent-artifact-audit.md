# PR97 independent artifact audit

Audit completed at 2026-12-01T14:48:22.886523+00:00. This is a read-only comparison of the qualified `338200d4` build and the clean `35bbd33c` rebuild. No implementation source, staging, package, or Git refs were changed by this audit.

## Result and boundary

**The strict raw-payload identity gate failed and remains false.** It expected only `/ack/share/ack/pdpv7/libsys.a` to change; 31 of 542 embedded payloads changed. The original failure is preserved in `strict-content-identity-failure.json` (SHA-256 `c54b280daad4e6832d8e534b11170ca4ea6efdeeb4788deded19ee9de16834a4`). The complete measurements and individual checks are in `independent-artifact-audit.json`.

**Supplementary result: all additional differences accounted for by MES ms_src nonce and ignored archive padding.** This does not claim that the EM archives or the complete package are byte-identical. Exact compiler/module and unaffected-payload identity supports bounded reuse of the original qualification evidence, whose source identity remains `338200d4`.

## Source and package identities

| Identity | Qualified old build | Current build |
|---|---|---|
| Revision | `338200d429b1778e0215836b32de5890b38a3362` | `35bbd33c26fc5123370a0db77d47266d4d37d9b1` |
| Git tree | `8476d08cf3eb6eaea2f23766566b653094312d72` | `602c0ecb8c5d000026444091c8d60f24ba2db0bf` |
| Source inventory SHA-256 | `c6af216728080ce8df4aec2812aa728625cb7a484f678e6e1268309397702f41` | `d70b481da37ce81291d1a7a0811e146bcb994e02d43f8cb6818fe24014d3cfce` |
| Native inventory SHA-256 | `fd0d04ff6606eda61591ee48ab915037b512aa5e67b34e346e447dd0fdca9a88` | `03f67b9031345468be5b4105fdfba9deff09d4724cd6146c4c7905822589e5a6` |
| ZIP SHA-256 | `7257df1720ba02e4705d1e9d5339006d6f7465f5968086b38f7d0bdc1305aaf9` | `95a8bf0c2d46c4c1ed98ad16505d561a9063a141f5fb184b14025a68f3151fe5` |
| Manifest SHA-256 | `06925052e9499351fbcde8fdc47ca91a314409c4c0e54c3423c2bb2bb826547c` | `1cc5230d58f25cdc5c83f6db5396b5b7fa94f0210be8dce6044f88286e93fefb` |
| Build receipt SHA-256 | `89513270d910f40c97fa32cce26c818a89a0bc91877afbe3ad291be826aa5d73` | `1fc5922e2b970059e39b7c362b3d749b8d89aa5d54f2afdac19c116fc6db0cc1` |

The tracked source change is exactly `plat/pdpv7/libsys/signal.s` plus new `tests/wasm/pdpv7/signal-errors.c`. The source was clean at both the start and end of the audit. Independently recomputed current source inventory: 9,090 files; old inventory: 9,089.

Both packages contain 146 files, with unique ZIP member names, complete manifest inventories, correct per-file hashes/sizes, matching build-receipt hashes, and exact new ZIP/directory agreement. Old ZIP size: 11,468,065 bytes; new: 11,468,483 bytes. Of the 146 package files, **144 are byte-identical**. Only `manifest.json` and `filesystem.json` differ. Every one of the **132 `.mjs`/`.wasm` files (71 JavaScript modules, 61 Wasm modules)** is byte-identical, including all compiler stages and runners. Capability, driver, runner, stage, limit, and toolchain contracts are unchanged. This is a full 23-target package build, not a new full 23-target execution qualification.

## Embedded and native contents

All 542 embedded paths and their manifest hashes/sizes were checked; each current embedded payload matches its native-staging source under the existing archive-header normalization. **511 payloads are byte-identical**, including every 8051 payload and every non-EM payload except PDPV7 `libsys.a`. The other 30 differing payloads are EM libraries: seven each for `em22` and `emvm`, eight each for `em24` and `em44` (the latter two additionally have `liba68s.a`). Exact paths and old/new hashes are recorded in the JSON.

The native inventory remains 638 files. **420 are byte-identical**, including all native compiler/tool binaries and non-archive files. All 218 changed native files are archives: 187 differ only in the date/owner/mode header fields already normalized during embedding; 30 have the explicitly bounded EM differences below; one has the intended PDPV7 change. The old native inventory and embedded `nativeSha256` values are cross-bound to the retained `338200d4` matrix receipt. Current native hashes were recomputed from staging. File paths/types/modes are unchanged. No native compiler rebuild drift was found.

## EM differences: parsed source metadata and ignored padding

Across the 30 changed EM archives, all **2,428 member names and their order** are unchanged. Exactly **1,846 member payloads** differ. Every such member has a final, completely parsed `MES ms_src (4)` record. Only the nonce of its generated `.../.obj/wasm/tmp/ack.ack-<hex>.i` filename and the encoded string length differ. The source line count, record offset, and **every preceding byte** are identical. These are structured EM source/profiler records, not an unrestricted string substitution. All member payloads become equal under this single-record normalization.

There are **415 changed member lengths**, derived solely from the filename lengths. Outside `ar_size`, there are **394 alignment-byte presence changes and 89 alignment-byte value changes**. The audit independently simulates `util/arch/archiver.c`'s initially zeroed 10 KiB `io_buffer`: `add()` reads the exact member bytes but writes an even-rounded length, so the pad can retain a previous buffer byte. Every old/new EM alignment byte is reproduced (1,230 old and 1,228 new); none is unexplained. `copy_member()` skips this byte. Apart from the declared lengths, every embedded archive-header byte is unchanged.

Observability is deliberately limited: `h/em_mes.h` defines `ms_src = 4`; `modules/src/em_mes/C_ms_src.c` emits line count and NUL-terminated source filename; `modules/src/em_mes/em_mes.3` identifies profiler use. Ordinary `em_opt` preserves it, so raw libraries, decoders, and source/profiler consumers observe the difference. `util/ego/ic/ic.c` discards it. The `em22`, `em24`, and `em44` platform descriptors select `em_ass`, whose `util/ass/assci.c` explicitly ignores `ms_src` and consumes its arguments. The linker claim is limited to these three targets; the EMVM final linking route was not independently audited here. EMVM has the same exhaustive unchanged instruction/data-prefix proof. No instruction, runtime-data string, or non-source record was normalized.

The JSON records each changed member's old/new hashes, lengths, filename, line count, record offset, and unchanged-prefix hash; each padding change is recorded separately. This establishes bounded content equivalence, while leaving package/archive reproducibility as an explicit limitation.

## Intended PDPV7 archive change

Embedded `pdpv7/libsys.a` changes from 25,486 bytes / SHA-256 `b148c6cc9d21f92efcaa02ce9cb35117938961d26c4c385c8968656e4ad13e83` to 25,508 bytes / SHA-256 `71e7904cc1f3a375c0970d549dab8d92e9db8f8bee75eae90607afbe076a803a`. All **82 member names/order** remain identical. Only `signal.o` and `__.SYMDEF` member contents differ; the other **80 object payloads are byte-identical**.

The complete new `signal.o` byte sequence is reproduced by a minimal transformation of the old object: redirect its carry-set syscall-error branch at text offset 174 from 194 to the appended cleanup at 206; append 12 bytes (`411d0400c10cb1150000f401`) to restore/pop the saved handler and branch to the existing error path; add exactly one `dvect` relocation at offset 214; update only the resulting section/header/name-table file offsets. Text grows from 206 to 218 bytes, and the object from 597 to 619 bytes. Existing relocations, semantic symbols, strings, and non-text section contents remain identical.

The symbol index still contains the same 85 symbols pointing to the same members. Exactly **24 index offsets** move by the required object-size increase; reconstructing those offsets reproduces the complete new index. One alignment byte after unchanged `execl.o` changes from `20` to `00`; it is outside that object and is reproduced by the same archive-buffer simulation (45 padding bytes checked per archive). All remaining embedded archive-header bytes are unchanged except the declared `signal.o` size. This is the intended signal repair with necessary container/index effects.

## Qualification provenance and remaining work

The **317 native-suite passes**, **120 affected-8051 native/Node matrix comparisons (120 executions per host)**, and **87 assembly controls** remain receipts from source `338200d429b1778e0215836b32de5890b38a3362`. Its focused 45 memory cases plus five driver contracts, 40 interrupt controls, 18 Pascal-write cases, and 104 profile controls likewise keep that original source boundary. Their bounded reuse is supported by exact identity of the relevant compiler and 8051 contents, rather than relabeling these executions as current-source runs.

The older complete 23-target matrix (592 comparisons, 408 executions and 184 not-run cells per host) remains source `c8d8746cdd82163e4365132f6030e19a713abe2d`. Current-source PDPV7 matrix and signal-fixture results are collected separately by the parent task; this audit does not count them as executions or await their completion. PDPV7 guest execution remains unavailable locally. Full current-source CI is still required. No aggregate count in this report turns static identity checks into new runtime tests.

## Reproduction

Run `python3 .obj/pr97-check/audit-content-identity.py` from the unchanged repository at `35bbd33c`. The helper SHA-256 recorded by this run is `189f6185e0a0ad49397703d954c60177bccf55ca284b304b88ac0153f190eb3d`. It reads the retained `338200d4` package/receipts under `.obj/delivery/code-memory-current/` and the current package/staging under `.obj/wasm/`. Its successful process exit means the supplementary bounded-difference audit completed; the separate strict raw-payload gate remains explicitly **false**.
