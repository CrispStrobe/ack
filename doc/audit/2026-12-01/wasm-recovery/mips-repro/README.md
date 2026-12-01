# MIPS assembler WebAssembly reproducibility delta

## Finding

The changed `stage-lib-ack-linuxmips-as.wasm` is explained by pre-existing nondeterministic token generation in `mach/mips/as/mktables.lua`. Its two `pairs(words)` loops, at lines 145 and 151, emit `definitions.y` and `tokens.y` in Lua table iteration order. Changing that order changes Bison token numbers, parser state numbers, table packing, and the addresses of later data. It does not require a change to the MIPS grammar or instruction encodings.

The generator is identical in both source revisions: Git blob `0c548cc8fca93bd184eb4ea621986870f6b4713a`. No tracked file under `mach/mips`, `mach/proto/as`, `plat/linuxmips`, `build`, or `scripts/build-wasm.py` changed between these revisions. The repository remained clean at `4cfe2bbb8980a21c8b01531c97918dfff01c16a4` during this analysis. No source or package was edited.

## Compared artifacts

| Item | Old CI distribution | Fresh local distribution |
| --- | --- | --- |
| Source revision | `4d9cb494d1d25df07d953166878eba021f4c4895` | `4cfe2bbb8980a21c8b01531c97918dfff01c16a4` |
| Module bytes | 90,388 | 90,230 |
| Module SHA-256 | `5dd52cbb09aef48ac3fc1be4eac4c29c41b7da7b389ef24d86420318e84c6034` | `07f0a0a46ec97ce06aae4f56ab6d014571d674ae59f2cb0996d5cae4c147bef6` |
| `YYLAST` | 2694 | 2615 |
| Entries in each packed `yytable` / `yycheck` array | 2695 | 2616 |
| Parser states / rules | 1313 / 348 | 1313 / 348 |

The 66,204-byte JavaScript wrapper is identical. Both manifests identify Emscripten 4.0.23, compiler source `7a5d93b50f6a3a35e85a0d2fc9e667b8498e6aed`, and release archive `aaa43392544d695232b70eda706d751f18980c2a`. All eight MIPS WebAssembly compile/link command arrays match after normalizing the absolute compiler executable and final output path. Native host compiler versions differ, but that difference is not necessary to produce the token-order variation described below.

## Direct correspondence to the old module

1. Decode each module's active WASM data segments into initialized linear memory, then read its `keytab` entries. Both contain the same 319 keyword names and values. The generated block contains 221 keywords; 220 receive different numeric tokens. For example, the old first five generated keywords are `.le`, `tlbinv`, `movz`, `tne`, `addiu`; the new first five are `srlv`, `sb`, `jr.hb`, `lbue`, `ext`.
2. Replace only the 221 generated `OP_` declaration lines in the current preprocessed Bison input with the order independently recovered from the old module. Leave all grammar rules and semantic actions unchanged. Generate the parser with the current Bison 3.8.2.
3. Every parser array included in the old module matches that reconstructed parser byte for byte: `yytranslate`, `yypact`, `yydefact`, `yypgoto`, `yydefgoto`, `yytable`, `yycheck`, `yyr1`, and `yyr2`. `parser-correspondence.json` records lengths, hashes, addresses, and the exact Bison command. The tracing arrays `yyrline` and `yystos` are absent from both optimized modules.

Three independent runs of the unchanged Lua generator on the same host produced three different `definitions.y` orders and three different `tokens.y` orders. The sorted line sets were identical, and `rules.y` was byte-identical in all three runs. Five Bison runs with one fixed input produced identical parser tables. These observations isolate the nondeterminism to Lua token emission, upstream of Bison and Emscripten.

## WASM changes

Neither module has custom/debug sections. Printable string sets are identical. Type, import, function, table, memory, export, and element section payloads are identical. The code sections are both 61,772 bytes. Data section payload size decreases by 158 bytes; segment count changes from 741 to 695 as zero ranges and table packing change.

The disassembled function bodies have the same instruction structure. All 1,110 changed instruction lines are numeric constants or memory offsets, fully accounted for as follows:

| Changed lines | Explanation |
| ---: | --- |
| 1,100 | Data/BSS addresses move down 320 bytes after the two packed parser arrays each shrink by 158 bytes, with alignment. |
| 3 | The `yytable` base moves from 13184 to 13024. |
| 3 | The `YYLAST` bound changes from 2694 to 2615. |
| 2 | The unsigned 16-bit encoding of `YYPACT_NINF` changes from 65067 (-469) to 65041 (-495). |
| 2 | The `OP_LL` token number changes from 449 to 509, consistent with the generated header and keyword table. |

The global stack pointer also moves down 320 bytes, consistently with the data/BSS relocation. There are no unexplained instruction differences. Exact section hashes and the complete numeric change inventory are retained in `sections.json` and `code-delta.json`.

## Disposition

This is a scoped, pre-existing package reproducibility issue. The evidence does not show a PR91 MIPS wrong-code regression. This investigation establishes the origin and consistency of the binary differences; execution qualification of compiler routes remains part of the parent task's separate native/Node matrix.

Do not claim byte-for-byte identity of the old and new distributions. A future reproducibility change can collect and sort the keyword keys once, then use that ordered list for both emission loops. No such change was applied to the frozen delivery source, and no new regression suite was added during this investigation.

## Evidence

`summary.json` binds the module hashes, generator blob, source identities, build receipts, tool versions, normalized commands, keyword permutation, parser correspondence, and code changes. The small companion JSON files and extracted declaration lists provide the underlying observations. `evidence.zip` contains only this compact report and metadata; the original modules, disassembly, regenerated parser files, and exploratory outputs remain in the analysis directory.
