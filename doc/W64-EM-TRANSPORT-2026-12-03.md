# W64 EM transport and frontend boundaries — 2026-12-03

This is a bounded audit of source `c0dd3410151a26ff5bafe4da09079b84b85b78c2` using only the already-built tools in `/workspace/scratch/b167394db561/ack/.obj/w64-baseline-staging`. It makes no claim that W64 is complete, that EM44 executes integer64 arithmetic, or that six non-C frontends have been upgraded. No parent tracked file was edited, no build was started, and no new worktree was made.

## Retained evidence

The complete original audit directory is retained in [em-transport.tar.gz](audit/2026-12-03/w64-integers/em-transport.tar.gz), with [SHA-256 checksums](audit/2026-12-03/w64-integers/em-transport.sha256) for this report and the archive. Archive entries are rooted at `w64-em-boundaries/`; evidence filenames below refer to that extracted directory.

The final `qualification.json` records **61 tool commands and 49 passing checks**, including expected failures. `probe.py` reproduces them. The archive preserves all original contents: tool hashes, source fixtures, compact/readable outputs, linked images, disassembly, stdout/stderr, interpreter logs, the preliminary failed checks and their corrected probes, and the original `audit.md`. `source-manifest.json` verifies that all 37 inspected source files match baseline commit `c0dd3410151a26ff5bafe4da09079b84b85b78c2` byte for byte.

Verify the package from the repository root:

```sh
sha256sum -c doc/audit/2026-12-03/w64-integers/em-transport.sha256
```

The archive uses sorted members, normalized ownership and permissions, zero timestamps, and a gzip header without a filename. Its generation was repeated and the resulting bytes compared; every archived regular file was also compared with its original. No production source changed during this packaging step.

## Executed EM boundary results

| Route | Observed baseline result |
| --- | --- |
| Readable EM to compact EM to readable EM | All nine signed/unsigned eight-byte initializer strings and their `I8`/`U8` suffixes preserved exactly. Re-encoding the decoded source recreates identical compact bytes. |
| `em_opt -m10`, `em_opt2 -m10` | Both accept the same constants and preserve the complete token multiset. Each output independently survives byte-identical decode/re-encode. |
| `em_ego -O6` followed by `em_opt2 -m10` | Each stage preserves the nine exact typed strings. Both outputs independently survive byte-identical decode/re-encode. This demonstrates transport of exported constant data, not wide arithmetic folding. |
| Full EM assembler, `-2147483648I4` and `4294967295U4` | Both controls assemble successfully. |
| Full EM assembler, `-9223372036854775808I8`, `18446744073709551615U8`, and `0I8` | All three fail with `Size of initializer exceeds loader capability`. The zero case isolates the width restriction from numeric range. |
| Otherwise valid EM44 image containing `ADI 8`, `ADU 8`, or `CMI 8` | All three images assemble; disassembly confirms the requested operation remains. The full interpreter exits 1 with `Illegal odd or zero argument` (`EODDZ`). |
| Otherwise valid EM44 image containing `CII` from four to eight bytes | Image assembles; disassembly confirms `CII`. Interpreter exits 1 with `Illegal instruction` (`EILLINS`). |
| `ADI 4` and four-to-four-byte `CII` controls | Images assemble and execute, exit 0. |
| Eight-byte bytewise `AND` control | Image assembles and executes, exit 0. Byte-group instructions are a different capability from integer arithmetic. |
| Procedure returning eight zero bytes, caller loading them with `LFR 8` | Image assembles and executes, exit 0. Existing return-area/block transport is not integer64 arithmetic support. |

The nine exact typed tokens are:

```text
-9223372036854775808I8
9223372036854775807I8
9007199254740991I8
9007199254740992I8
9007199254740993I8
-9007199254740993I8
9223372036854775808U8
18446744073709551615U8
9007199254740993U8
```

### Reproduction

The commands below preserve the original executed environment paths. The archived runner is `w64-em-boundaries/probe.py` and deliberately retains the original baseline staging path. A replay in another environment must provide that same baseline staging or adjust `STAGING` in an extracted working copy; the archived original remains unchanged.

The original complete replay command was:

```sh
source /workspace/scratch/b167394db561/build-deps/env.sh
python3 /workspace/scratch/b167394db561/w64-em-boundaries/probe.py
```

All raw argument arrays, exact shell-rendered command strings, exit codes, and stderr are recorded in the archived `w64-em-boundaries/qualification.json`. Representative commands below use the same preserved staging; run from `/workspace/scratch/b167394db561/w64-em-boundaries`:

```sh
staging=/workspace/scratch/b167394db561/ack/.obj/w64-baseline-staging
export ACKDIR="$staging"
"$staging/lib/ack/em_encode" typed.e typed.k
"$staging/lib/ack/em_decode" typed.k encoded.decoded.e
"$staging/lib/ack/em_opt" -m10 typed.k > typed-em_opt.m
"$staging/lib/ack/em_ego" -O6 -P "$staging/lib/ack/ego" -M"$staging/share/ack/ego/em44.descr" typed-em_opt.m > typed-ego.gk
"$staging/lib/ack/em_opt2" -m10 typed-ego.gk > typed-ego-opt2.g
"$staging/lib/ack/em_decode" typed-ego-opt2.g ego-opt2.decoded.e
"$staging/lib/ack/em_encode" ego-opt2.decoded.e ego-opt2.roundtrip.k
```

The runtime refusal probe deliberately bypasses the peephole optimizer:

```sh
"$staging/lib/ack/em_encode" adi8.e adi8.k
"$staging/lib/ack/em_ass" -sx "$staging/share/ack/em44/c-ansi.m" -o adi8.out adi8.k "$staging/share/ack/em44/libc.a" "$staging/share/ack/em44/libsys.a" "$staging/share/ack/em44/libend.a"
"$staging/lib/ack/em_int" -d -madi8-disassemble.int.mess adi8.out
"$staging/lib/ack/em_int" -madi8.int.mess adi8.out
```

`adi8.e` contains:

```text
 mes 2,4,4
 exp $main
 pro $main,0
 zer 8
 zer 8
 adi 8
 asp 8
 loc 0
 ret 4
 end 0
```

A preliminary driver invocation at `-O0` still ran the peephole optimizer and reduced `ZER 8; ZER 8; ADI 8` to `ZER 8`. That initial success was not an interpreter result for `ADI 8`. `preflight-driver-qualification.json` and `adi8-driver-disassembly.stdout` preserve the observation; the final runner uses direct compact encoding and `em_ass`, then checks the linked instruction by disassembly.

### Source explanation

All paths below are relative to `/workspace/scratch/b167394db561/ack`.

- `modules/src/read_em/reade.c` keeps a typed integer's decimal text in `ema_string`; `modules/src/read_em/readk.c` reads `sp_icon`/`sp_ucon` as a width plus string. `modules/src/em_code/em.c:C_pt_wcon` writes that representation. There is no binary64 numeric detour in this transport.
- `util/opt/getline.c` stores `ARGICN`/`ARGUCN` as constant text plus width; `util/opt/putline.c` emits it again. The ego equivalents are `util/ego/ic/ic_aux.c` and `util/ego/ca/ca_put.c`.
- `util/ass/assci.c:extvcon()` explicitly errors when `consiz > 4` before its existing `myatol`/`extarb` numeric emission. Accepting more text in the encoder cannot remove this loader restriction.
- `util/int/text.h:arg_wi()` accepts two- or four-byte integer widths compatible with the word size. `util/int/do_intar.c:DoADI`, `util/int/do_unsar.c:DoADU`, and `util/int/do_comp.c:DoCMI` use it. `util/int/do_conv.c:DoCII` has only the supported 1/2/4-byte cases and traps otherwise. `util/int/do_logic.c:DoAND` operates on byte groups using the broader `arg_w()` check.

## Frontend source mapping inventory

The `linux386` and `linux68k` descriptors have word/int/pointer/long widths of four bytes. Their separate `q=8` and `CC_ALIGN=-Vrq{q}.{qa}n1` enable C `long long`; the common non-C frontend commands do not receive that `q` width. The relevant common commands are in `lib/descr/fe`; platform settings are in `plat/linux386/descr`, `plat/linux68k/descr`, and `plat/em44/descr`.

| Frontend | Actual source mapping on current relevant profiles | Specific limitation/evidence |
| --- | --- | --- |
| Pascal | `integer` maps to target `int_size`, which must equal word size. Optional extension `long`, enabled by `-d` (`ack --d`), maps to `long_size`; the driver supplies `l=4`. Thus integer is 16 or 32 bits depending on profile, and the extension long is 32 bits. | `lang/pc/comp/main.c` enters `integer` and conditional `long`; `lang/pc/comp/type.c:CheckTypeSizes/InitTypes` enforces word/pointer sizes 2 or 4 and initializes those types. With the long extension enabled, the size guard permits long up to twice int width. This is not an explicit universal rejection of a manually configured eight-byte long, nor evidence that such a configuration works end to end. |
| Modula-2 | `INTEGER`/`CARDINAL` use `int_size`; `LONGINT` and the optional `LONGCARD` extension use `long_size`. Current driver `l=4` makes both long types 32 bits. `LONGREAL` is the separate eight-byte floating type. | `lang/m2/comp/type.c:InitTypes`, `main.c:AddStandards` (LONGCARD requires option `l`), and `cstoper.c:InitCst` (long width cannot exceed host `sizeof(arith)`). Manual size overrides are host dependent and unqualified. A type named LONGINT is not automatically 64 bits. |
| ACK BASIC | `%` selects `INTTYPE`; its storage and integer operations use `BEMINTSIZE`, set from driver `-Vw{w}`. Current profiles give 16/32-bit integers. `!` and `#` select floating categories, both stored with `BEMFLTSIZE`; the driver supplies double width eight. Default variables are `DOUBLETYPE`. | `lang/basic/src/basic.lex:typechar`, `symbols.c:initdeftype/get_space`, `parsepar.c:parseparams`, and `gencode.c` use these categories and widths. The eight-byte default numeric type is floating point, with no separate exact signed/unsigned integer64 category in this frontend. This is the bundled ACK BASIC frontend, not a separately designed BASIC dialect. |
| Fortran/f2c | The driver translates Fortran to C with `f2c -A`. `integer` is generated as C `long int`, `shortint` as `short int`; target long remains four bytes. Compiler type categories contain `TYSHORT` and `TYLONG`, and the default size table is two/four bytes. | `lang/fortran/comp/f2c.h`, `machdefs.h` (`SZSHORT=2`, `SZLONG=4`), `init.c`, and `proc.c:lengtype`. The executed `INTEGER*4` control passes. `INTEGER*8` exits 1 with `incompatible type-length combination`; requested width eight is not accepted as an integer64 mode by this baseline translator. |
| Occam | Values are the target's signed 32-bit long, independently of host `long`. The driver supplies `-Vw{w}p{p}l{l}` with `l=4`. | `lang/occam/comp/occam.g:main` explicitly requires `vz == 4`, word/pointer widths 2 or 4, and pointer width at least word width. `frontend.h:ocm_integer` implements fixed 32-bit normalization. Executed `em_occam -Vw4p4l4` with `SKIP` passes; `-Vw4p4l8` exits 1 with `unsupported Occam word/pointer/long sizes`. |
| Algol 68S | Restored model44 uses four-byte word/integer/pointer and eight-byte real; model24 uses two-byte word/integer, four-byte pointer, eight-byte real. Both size models allocate four bytes to `SZLONG`. | `lang/a68s/models.py` and the size-field order in `bootstrap.py`; selected constants in `aem/a68sdec.p`; integer and long-integer mode descriptors in `aem/a68sin.p`. Historical long-mode names and eight-byte real storage do not establish an integer64 implementation. This audit did not execute new Algol wide syntax probes. |

### Executed frontend refusal controls

`integer8.f` differs from its passing control only in the declared integer width:

```fortran
      PROGRAM WIDE
      INTEGER*8 N
      N = 1
      END
```

Exact commands:

```sh
"$staging/lib/ack/f2c" -A < integer4.f
"$staging/lib/ack/f2c" -A < integer8.f
"$staging/lib/ack/em_occam" -Vw4p4l4 < skip.ocm
"$staging/lib/ack/em_occam" -Vw4p4l8 < skip.ocm
```

The first and third commands exit 0. The second and fourth commands exit 1 with the diagnostics recorded in the table. These are deliberate refusal boundaries; they are not failures of the newly repaired native C long-long route.

## Scope and next bounded work

The exact-string transport requirement has a useful baseline witness. The full EM assembler and interpreter still need explicit integer64 implementation work; merely allowing `I8`/`U8` or adding a frontend name would leave those paths incomplete. Any later full-EM change should retain these refusal probes as transitional expectations and turn them into independent value checks only when the corresponding implementation lands.

Pascal and M2 need a separately specified language mapping and value ABI before wider `long` widths can be advertised. BASIC needs an actual exact-integer type/category rather than treating eight-byte floating values as integer64. Fortran needs new accepted integer representation and f2c/runtime mapping, and Occam's fixed 32-bit policy should remain explicit unless intentionally redesigned. This audit does not change any address width, native ABI, or public support claim.
