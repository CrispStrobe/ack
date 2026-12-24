# On-Demand and Tiered CI Workflows

ACK separates fast pull-request feedback from full cross-platform qualification
and release builds.

## Automatic Pull Request Checks

Every non-draft pull request runs:

- **`C/C++ CI / quick`** ([`.github/workflows/ccpp.yml`](../.github/workflows/ccpp.yml)):
  builds the compiler and full EM interpreter and runs fast frontend, driver,
  EM44/EM22, and Cortex-M smoke tests.
- **Path-scoped PR checks** in [`ccpp.yml`](../.github/workflows/ccpp.yml):
  - **`arm-check`**: runs automatically when a PR modifies `mach/arm/**`,
    `plat/linuxarm/**`, `mach/proto/top/**`, or `util/ego/**`. Builds
    `PLATS=linuxarm` and executes `mach/arm/tests/run.py` under `qemu-arm` with
    `ACK_ARM_TOP_VERIFY=1`, plus a bounded ARM random-C differential check.
  - **`avr-check`**: runs automatically when a PR modifies `mach/avr/**`,
    `plat/atmega328p/**`, `tests/mach-avr/**`, `tests/atmega328p/**`, or
    `mach/proto/mcg/**`. Builds `PLATS=atmega328p` and runs the ATmega328P
    driver probe and SDK tests under `avr8js`.
  - **`wasm-contracts`**: runs automatically when a PR modifies `wasm/**`,
    `tests/wasm/**`, or `scripts/generate-target-data-models.py`, verifying the
    Wasm JS/TS API and target catalog contracts.

## Opt-In Pull Request Labels

Add a label to a pull request when you want deeper qualification before merging:

| Label | Workflows / Jobs triggered |
| --- | --- |
| `ci:full` | Full `build-linux`, `build-macos`, `build-windows` in `ccpp.yml`, plus `wasm.yml`, `brickwright-smoke.yml`, and `cuf64-runtime.yml` |
| `ci:compiler` | `build-macos` and `build-windows` in `ccpp.yml` |
| `ci:targets` | Full emulator test matrix in `target-matrix.yml` |
| `ci:analyze` | Host static analysis (`-fanalyzer`) and compiler ASan/UBSan checks in `host-analysis.yml` |
| `ci:aarch64` | Apple Silicon / AArch64 prototype checks in `w5-aarch64.yml` |

## Local Equivalents

Run the same tiers locally via [`scripts/ack-test.py`](../scripts/ack-test.py)
or the `Makefile` convenience targets:

```sh
python3 scripts/ack-test.py --list
make PLATS="em44 em22" check-quick
make PLATS="linuxarm" check-arm
make PLATS="atmega328p" check-avr
make check-wasm
make check-sanitize
```
