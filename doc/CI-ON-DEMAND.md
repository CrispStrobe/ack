# On-Demand and Tiered CI Workflows

ACK separates fast pull-request feedback from full cross-platform qualification
and release builds.

## Automatic Pull Request Checks

Every non-draft pull request runs:

- **`C/C++ CI / quick`** ([`.github/workflows/ccpp.yml`](../.github/workflows/ccpp.yml)):
  builds the tools and runtimes needed for frontend, driver,
  EM44/EM22, and Cortex-M smoke tests.
- **Path-scoped steps** at the end of the same job. They use its build, and wait
  for no second runner:
  - **ARM**: runs automatically when a PR modifies `mach/arm/**`,
    `plat/linuxarm/**`, `mach/proto/top/**`, or `util/ego/**`. Executes
    `mach/arm/tests/run.py` under `qemu-arm` with
    `ACK_ARM_TOP_VERIFY=1`, plus a bounded ARM random-C differential check.
  - **Assembler and EGO** changes in the shared, MC6800 or Thumb
    assembler, EGO or the two test scripts run section bounds checks
    on the staged 16-bit and 32-bit assemblers and exercise the EGO
    table generators with valid and malformed input.
  - **Shared NCG** checks register overlaps and invalidation regressions
    on ARM, then generates assembly for i386, m68k and PowerPC. Run
    `python3 scripts/ack-test.py --suite ncg` with these tools staged.
    `ACK_NCG_VERIFY=1` checks register tables and detects cached tokens
    left behind by unconditional set invalidation. The suite compares
    ARM and PowerPC assembly for pointer stores with verification off and on.
  - **Fortran** checks Clang diagnostics for changes to `lang/fortran/comp`,
    including implicit function calls in the grammar actions.
    Run `python3 scripts/ack-test.py --suite fortran-warnings` after building.
    Review per-file changes before using
    `python3 scripts/check-fortran-warnings.py --write-baseline`.
  - **AVR**: runs automatically when a PR modifies `mach/avr/**`,
    `plat/atmega328p/**`, `tests/mach-avr/**`, `tests/atmega328p/**`, or
    `mach/proto/mcg/**`. Runs the ATmega328P
    driver probe and SDK tests under `avr8js`.
  - **Wasm contracts**: runs automatically when a PR modifies `wasm/**`,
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

## Main pushes and release qualification

Source changes on `main` and `default` still get C/C++ Linux compiler
checks. The Wasm workflow checks its source paths on `main`. README,
plan, history and documentation edits skip the compiler workflow when
they are the only changes.

Use `ci:targets` or dispatch the target matrix for host and emulator
coverage beyond the regular checks. A new qualifying event replaces an
older matrix for the same PR. Manual and release runs have separate
groups so they keep the requested revision and inputs.

Dispatch the Brickwright Wasm package workflow to qualify or publish a
specific revision. Source-addressed tags, version tags and release
rehearsal branches retain their release workflows. See the [release
instructions](RELEASING.md).

## Local Equivalents

Run the same tiers locally via [`scripts/ack-test.py`](../scripts/ack-test.py)
or the `Makefile` convenience targets:

```sh
python3 scripts/ack-test.py --list
python3 scripts/ack-test.py --suite controls
make check-quick
make PLATS="linuxarm" check-arm
make PLATS="atmega328p" check-avr
make check-wasm
make check-sanitize
```


## Differential test budgets

Run `python3 scripts/ack-test.py --suite cortex-m` with the Thumb tools and
the MPS2, micro:bit and STM32 runtimes staged. Use `--suite linux-programs`
with the Linux i386, 68k, MIPS and PowerPC SDKs and QEMU user emulators.

The weekly job runs 240 seeds at five levels. The ARM pull-request check
runs 12 ordinary seeds and six with register arguments. The micro:bit
check runs five. The main and target matrix jobs keep their fixed seed
counts and three levels. See the [replay guide](../tests/random-c/README.md)
for failure artifacts and reduction.
