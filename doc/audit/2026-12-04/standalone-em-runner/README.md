# Standalone full EM runners

[PR #169](https://github.com/CrispStrobe/ack/pull/169) provides the Linux x86-64
command and portable Node/browser API for linked EM22 and EM44 programs.
Download the candidate packages below or reproduce them from the [retained
parent SDKs](candidate-175292eb/parents/). The [usage
guide](https://github.com/CrispStrobe/ack/blob/175292eb74e96315c3a1f4ee286c06c382ccd584/doc/FULL-EM-RUNNER.md)
shows how to run the included images.

| PR #169 build from `175292eb` | Size | SHA-256 |
| --- | ---: | --- |
| [Linux x86-64 CLI](candidate-175292eb/ack-em-runner-175292eb74e96315c3a1f4ee286c06c382ccd584-linux-x86_64.tar.gz) | 203,977 bytes | `e03ccb481cf8bf9c36c78669b4dccae169ee4811bc4494c2fd3aad4909671514` |
| [Portable Wasm runner](candidate-175292eb/ack-em-runner-wasm.zip) | 115,699 bytes | `478c45040b93ddfc4fc6263078b21448c4c258c3a797bb3afb44a391ea27e591` |

| Source and purpose | Retained results |
| --- | --- |
| [Main at `734ac299`](main-734ac299/) | Derived standalone packages from the same-revision official Linux and Wasm SDK builds. Ran both models after relocation. |
| [Standalone PR at `175292eb`](candidate-175292eb/) | Rebuilt both parent SDKs from a clean checkout. Ran the three common images on Linux, Node, Chromium, Firefox and WebKit. Verified archive contents, refusals, reproducibility, native publication retries and independent guest state. |
| [Combined PRs at `85c8e414`](combined-85c8e414/) | Rebuilt the clean two-parent tree containing the [#168 driver/target batch](https://github.com/CrispStrobe/ack/pull/168) and [#169](https://github.com/CrispStrobe/ack/pull/169). Both merge orders produced the same tree. Native and Wasm driver traces distinguish genuine level zero from level one on both models. |

Two external compiler pilots used the standalone runners with their original
source fixtures.

- [Cowgol on the PR head](candidate-175292eb/cowgol/) and [on the combined driver](combined-85c8e414/cowgol/) check signed arithmetic at three integer widths on all five hosts. Identical readable EM linked to 1,863 bytes on the PR head and 1,955 bytes at genuine level zero on the combined driver. Both returned the eleven expected lines.
- [Compact CrispBASIC on the PR head](candidate-175292eb/crispbasic/) and [on the combined driver](combined-85c8e414/crispbasic/) exercise BASIC-to-C89 lowering, ACK C compilation and linking, readable EM re-linking, and execution of a compact arithmetic fixture and its expected line-numbered division-by-zero diagnostic. Node and each browser ran the compiler frontend locally.

These receipts cover the identified Linux-based host environment and original
fixtures. The manifests identify the v1 interfaces. The hosted runner rejects
an unsupported EM image version; embedding applications can inspect the
manifest to select a compatible package API. Durable signed releases, further
native host platforms, and downstream pin changes have their own qualification.

The [hosted Wasm artifact and independent replay](candidate-175292eb/hosted-wasm/)
preserve the Linux and portable packages built together by GitHub's Wasm job.
The replay verified the original artifact digest and repeated the common-image
checks on Linux, Node, Chromium, Firefox and WebKit.
