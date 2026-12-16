# DOS386 loader qualification after ACK #128

The loader assigns the full 32-bit ESP before its first push on the
temporary DPMI stack. ACK merged the fix as
`13eee468bcae3f8374efb3413ed8f4cd4b340a1b`.
[ACK #128](https://github.com/CrispStrobe/ack/pull/128).

## Exact historical package and hosted matrix

| Evidence | Source or identifier |
| --- | --- |
| Published package | [ACK Wasm release at `13eee468`](https://github.com/CrispStrobe/ack/releases/tag/brickwright-wasm-13eee468bcae3f8374efb3413ed8f4cd4b340a1b), `ack-wasm.zip` asset ID `826109329`, 13,682,898 bytes, SHA-256 `b2a61a490ea49e204615bd808923789ca8fc1c941ddfa76227385db75b980ac5` |
| Package build and publication | [Push run 47057423865](https://github.com/CrispStrobe/ack/actions/runs/47057423865), package artifact ID `15697020179` |
| Hosted compiler and DOSBox-X guest checks | [Push run 47061141859](https://github.com/CrispStrobe/ack/actions/runs/47061141859) at the same revision, artifact ID `15700868109`, 208,811,360 bytes, SHA-256 `63d7c1e3e53fa377f7dbf183120c2a1d89995a3d1284989a0c768968b9cf4676` |

The exact-merge hosted run passed the packaged compiler check, the DOS
Occam check with DOSBox-X and CWSDPMI, and the advertised target matrix
with Node, Chromium, Firefox, and WebKit. The
[post-merge artifact audit](audit/2026-12-15/dos386-loader-artifact-audit.json)
verified the original ZIP digest, 50 retained files and five source hashes
against `13eee468`. The DOSBox-X success case captured `RESULT.BIN` as
`00 00`. Its nonzero control captured `01 00` and was rejected by the
zero-status oracle. Both captured stdout `4f 4b 20 0d 0a`, empty stderr,
and DPMI probe words AX `0000` and BX `0001`. The independent audit of
the earlier `51c3e61b` run remains available.
[Earlier DOS386 matrix](WASM-DOS386-MATRIX-2026-12-03.md).

## Exact historical downstream adoption

Brickwright [PR #2148](https://github.com/CrispStrobe/brickwright/pull/2148)
adopted the package from `13eee468` and merged at
`7f523d9bc13dd234f52f099608c9ecf15e45ec5d`. The
[committed manifest](https://github.com/CrispStrobe/brickwright/blob/7f523d9bc13dd234f52f099608c9ecf15e45ec5d/overlay/scratch-gui/static/ack-wasm-cpm/manifest.json)
has the published manifest SHA-256
`44a5aaeba5dc5ae496bac79654dca12415cc0784351dfd16addef62a91aec181`.
Its DOS386 stub is 808 bytes with SHA-256
`0c865f5c65aff4e683c0bba1c410f9c679fd2a8081e60b88ea01a8fb929a5724`.
The [previous manifest at the downstream parent](https://github.com/CrispStrobe/brickwright/blob/29b9cdeb7572003c530c64f7c5b125b2c26d20c9/overlay/scratch-gui/static/ack-wasm-cpm/manifest.json)
identifies ACK `ea20570b` and an 804-byte stub with SHA-256
`0e5e47c0cfe596d94c20312919b7e1abd56779d310f8b2b21869355c9ed3fea0`.

The downstream PR reports reproducing the FreeDOS stack fault with the
previous package and returning to the prompt with the new package for the
Fortran and Algol 68S cases. Its
[committed test](https://github.com/CrispStrobe/brickwright/blob/8bac6cb33d99e6211a6c5941f36009e921a21e50/test/ack-execution-qualification.test.mjs#L102-L171)
also covers C, Pascal, Modula-2, and ACK BASIC. The test requires the CWSDPMI
banner, exact expected VGA row, DOS prompt, and absence of a fault. It runs
when `BW_ACK_FREEDOS_MEDIA` is set. The
[successful debugger-focused run](https://github.com/CrispStrobe/brickwright/actions/runs/47060119035)
uses a [separate test list](https://github.com/CrispStrobe/brickwright/blob/8bac6cb33d99e6211a6c5941f36009e921a21e50/.github/workflows/debugger.yml#L99-L122).
The earlier screen observations cover the banner, output and prompt. A
separate FreeDOS replay compiled with the exact published #128 package
and captured the mounted floppy at the returned prompt. The Fortran case
had `RESULT.BIN` `00 00` and stdout `ACK wasm Fortran` followed by CRLF.
The nonzero control had `RESULT.BIN` `01 00` and stdout `OK ` followed by
CRLF. Both captured empty stderr and DPMI probe words AX `0000` and BX
`0001`. The Algol hello reached the protected-mode x87 guard before a
child status was available. With the original debugger profile it returned
`00 00`, empty stderr, the same DPMI probe words, and the complete Algol
startup, hello and completion transcript. The hosted artifact supplies
`RUNNER.COM`, `DPMIPRB.COM` and `guest-exit-one.exe`. The downstream test
patch has passed applicability and syntax checks against Brickwright
`91a2907b31357247246d9c0e410893147fdd7e9b` and awaits integration.
[FreeDOS replay and input hashes](audit/2026-12-15/dos386-freedos-guest-replay.json).

The exact [Brickwright #2800](https://github.com/CrispStrobe/brickwright/pull/2800)
test also passed on downstream base `8a50b50e5c` with the published ACK
`5423311c9` SDK. The replay verified Fortran and Algol termination words
`00 00`, the exit-one word `01 00`, all three transcripts, and the DPMI
probe. The legacy screen checks passed. The separate guarded Algol
control refused x87 execution before writing a termination word.
[Current replay and input hashes](audit/2026-12-16/dos386-current-brickwright-replay.json).

The next replay can use the historical downstream checkout, the original ACK
release, and the media pinned in its
[catalog](https://github.com/CrispStrobe/brickwright/blob/8bac6cb33d99e6211a6c5941f36009e921a21e50/overlay/scratch-gui/src/lib/bw-machines/guest-downloads.js#L29-L60).
The catalog pins [FreeDOS 1.4 1200 KiB](https://github.com/CrispStrobe/brickwright-media-lab/blob/23e7838ab732a5f0a1a2c15ebfe468e1bfe31403/projects/dos-guest-media/freedos-1200.img)
at SHA-256 `5feef85e05b161d242f9e816b86d72e16ed24ffe90d5c19cbfc215beb109e7d9`
and [CWSDPMI](https://github.com/CrispStrobe/brickwright-media-lab/blob/c84d85eba292ea27665c6851087754b2a33c961b/projects/dos-guest-media/cwsdpmi.zip)
at SHA-256 `6ae65336f780e54dee889b5ac865992cf72738717aff5565ef84ccba3459e141`.
The downstream startup runs `CWSDPMI -p -s-` followed by `ACK.EXE`.

Full floating-point qualification has a separate x87 gate. Brickwright's
[later execution record](https://github.com/CrispStrobe/brickwright/blob/91a2907b31357247246d9c0e410893147fdd7e9b/docs/ACK-EXECUTION-QUALIFICATION.md)
records integer and text Fortran success, incorrect floating-point output
on the earlier 386 path, and the x87 guard. The original loader regression
covers protected-mode stack relocation and guest return. A new
source-bound acceptance run must verify the intended profile and actual
guest results.

## Bounded x87 replay with FreeDOS on QEMU

The published ACK `179fe09a7` SDK compiled `printf-ll.c` and the
ACK BASIC integer and floating `FOR` regressions for DOS386 at `-O0` and
`-O1`. QEMU 11.0.2 booted the prepared FreeDOS 1.4 floppy with
`-machine pc -cpu 486 -accel tcg -m 32 -boot a` and its bundled firmware.
The guest reused the pinned CWSDPMI and child-status harness. Each fresh
floppy began without result files. All six runs produced child result
`00 00`, empty stderr, the expected stdout, the DPMI probe words
`0000 0001`, and the completion marker followed by the DOS prompt.

Brickwright's x87 guard refused the same C formatter and BASIC floating
loop at both optimization levels. The formatter exhausted 72 million guest
steps with that guard disabled. The QEMU result qualifies this CPU profile
and these guest binaries. [Input hashes and transcripts](audit/2026-12-16/dos386-exact64-stdio.json).
