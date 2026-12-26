# Contributing to ACK

Thank you for your interest in contributing to the CrispStrobe fork of the
Amsterdam Compiler Kit (ACK).

## Quick Start

1. Follow the platform build instructions in [doc/WORKFLOWS.md](doc/WORKFLOWS.md).
2. You can build a subset of platforms directly without editing `Makefile`:

   ```sh
   make PLATS="em44 linuxarm" +compiler +em-interpreter
   ```

3. Run local checks with [`scripts/ack-test.py`](scripts/ack-test.py):

   ```sh
   python3 scripts/ack-test.py --list
   python3 scripts/ack-test.py --suite controls
   make check-quick
   make PLATS="linuxarm" check-arm
   make check-wasm
   make check-sanitize
   ```

`make check-quick` selects EM22 and EM44 by default and skips the Algol
bootstrap. Use `gmake` on macOS. For full builds on busy hosts, set
`ACK_A68_STEP_TIMEOUT` to a positive number of seconds per bootstrap
command. The default is 30. Limit Ninja jobs with `NINJA="ninja -j2"`.

## Pull Requests and Verification

- Open pull requests against `main` from a feature or fix branch.
- See the [random C workflow](tests/random-c/README.md) to reduce mismatches.
- Every compiler or runtime bug fix should include a minimal regression test
  that fails before the fix and passes after.
- For changes to new C backends (`mach/arm/top`, `mach/avr/mcg`, `mach/i51/be`,
  `mach/thumb/mcg`), keep builds warning-clean (`ACK_WERROR=1` stops at a warning) and run the compiler sanitizer
  check (`make check-sanitize`) or ARM verifier (`ACK_ARM_TOP_VERIFY=1`).
- See [doc/CI-ON-DEMAND.md](doc/CI-ON-DEMAND.md) for automatic path-scoped PR
  checks and opt-in CI labels (`ci:full`, `ci:targets`, `ci:analyze`).
- See [PLAN.md](PLAN.md) for current roadmap tasks and audit conventions.
