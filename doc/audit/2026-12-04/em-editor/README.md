# Browser editor verification, 4 December 2026

Chromium 151.0.7922.34, Firefox 153.0 and WebKit 26.5 each compiled, downloaded
and ran all six declared EM22 language fixtures and all seven EM44 fixtures.
Each download matched its retained native compiler output byte for byte. The
browsers also ran the CP/M C control, checked the EM24 and EMVM download-only
paths, exercised fresh input, output, diagnostics and exit status on both full
EM models, and cancelled an infinite loop and reran its saved image. Each
offline receipt covers a newly started browser with the HTTP server stopped.
Each browser compiled, downloaded and ran the C control for EM22, EM44 and CP/M
from the installed cache.

| Browser | With package server | After server shutdown |
| --- | --- | --- |
| Chromium | [Online](chromium.json) | [Offline](chromium-offline.json) |
| Firefox | [Online](firefox.json) | [Offline](firefox-offline.json) |
| WebKit | [Online](webkit.json) | [Offline](webkit-offline.json) |

The [composition receipt](composition.json) records the compiler, package,
fixture and asset hashes. These local browser runs used the compiler stages
from commit `ef95f1f1e092f2700339b171aa474db5e7d28e6e`, built in
[run 47259834789](https://github.com/CrispStrobe/ack/actions/runs/47259834789),
artifact `15808213669`. All 150 baseline package entries were verified before
applying the four editor/runtime assets, catalog metadata and refreshed
manifest. The test scope is compatibility with that retained compiler.
A fresh package build from the editor branch is a separate check.

The local commit IDs in the receipts and their published counterparts have
identical Git trees. The four tested editor/runtime assets also match the
published review head.

| Checkpoint | Local commit | Published commit | Shared Git tree |
| --- | --- | --- | --- |
| Online receipts | `4a7789606` | `5943a1f6b` | `f9b4af0c438b594025b9a95f55d94e494df15e39` |
| Offline receipts | `a212ddaf3` | `a4923b83c` | `efbeae32707578385fc1f1a0e86dce487e648d93` |
| Review head before these receipts | `a59ffd985` | `f3359d570` | `20783e45fb0183aa45d447918db4712692b20723` |
