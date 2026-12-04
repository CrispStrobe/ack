# Reconciled-source local EM64 replay

Clean source `bd8bdd8c8fd5cc29c12e3d414d78b81d86e7e692`, tree
`7e2009021169669e53c4dc74b7ae11a474912bc8`, passes all 343 parser cases and
76 native checks, retaining 36 runtime images. This source includes W64
composition `333e3903`, main's #148 merge and the #150 volatile/setjmp repair.
The current source remains clean and stable throughout the native run.

The targeted native make invocation regenerated its build graph and reported
no work for the four requested targets. All twelve current/baseline executable
hashes equal the earlier [aa99ef23 receipt](../aa99ef23/README.md). This is an
incremental build check with unchanged tool dependencies, not a second fresh
build of the full compiler. The earlier receipt retains the actual binaries
and fresh build logs from production source `b8b718df` and baseline `5d761e53`.

All runtime image hashes, independent integer oracles and generated EM input
and image bytes are unchanged. The 36 diagnostic files from expected traps
have new run-specific contents; their actual bytes are retained here, along
with every current input, output and report. Nothing is relabeled as an earlier
run or copied into the raw current-source report.

`native-qualification.json.gz` and `parser-qualification.json` retain all
actual commands and observations. `incremental-build.log` records the build
check. `execution-artifacts.tar.xz` contains 259 verified members (59,340
compressed bytes); `continuation-binding.json` records the archive/member
SHA-256 hashes and the exact comparison with the earlier evidence.

These results qualify the bounded local Linux LP64 EM transport/comparison
gate. Actual ELF32, native Mac/Windows, public Node/Chromium/Firefox/WebKit and
full combined compiler/package qualification remain separate hosted gates.
