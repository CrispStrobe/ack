# Full EM runner with the corrected optimizer driver

The [two-parent qualification commit](https://github.com/CrispStrobe/ack/commit/85c8e4140dec6c7f978236703427a6a7e2772f50)
combines [#168](https://github.com/CrispStrobe/ack/pull/168) at `52a30d27` and
[#169](https://github.com/CrispStrobe/ack/pull/169) at `175292eb`. Both merge
orders produced Git tree `7ab8fa12609b7a543b09feeb5f03530b86a28397`.
The parent PR heads and the shared branches retain independent integration status.

A clean Linux build produced both SDKs for EM22, EM44 and CP/M, then derived
the two runner packages in this directory. The [build summary](build-summary.json)
and compressed build log/receipt preserve the source, tool and package identities.

The [five-host execution](five-host.json) and [eight relocated native
runs](native-relocation.json) passed on freshly linked images. These tests
cover the genuine level-zero artifacts produced by the combined driver.

The [stage comparison](driver-stages.json) records native `-v` traces,
Wasm stage dispatch, linked bytes and guest executions in eight cells:
pure C and mixed C/EM on both EM22 and EM44, each at `-O0` and `-O1`.
No level-zero cell invoked the optimizer. At level one both compilers invoked
it once for pure C and twice for mixed C/EM, one pass per input module. Each
native/Wasm pair matched byte for byte and produced the expected output and
exit status. The two optimization levels emitted different bytes for each
program and model. [Original logs and images](stage-witness.tar.xz) and the
[check program](driver-stage-witness.mjs) accompany the observations.

Verify the files with `sha256sum -c SHA256SUMS`. The [usage
guide](https://github.com/CrispStrobe/ack/blob/85c8e4140dec6c7f978236703427a6a7e2772f50/doc/FULL-EM-RUNNER.md)
applies to both archives.
