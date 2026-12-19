# ACK 0.1.0-rc.2 — draft release notes

ACK 0.1.0-rc.2 adds the experimental e6800 emulator target and fixes compiler
and runtime behavior on several existing targets.

## Changes since rc.1

- Build MC6800 images with `ack -me6800` and run them in the emu6800 emulator.
  The source suite covers core operations and C, Pascal, and Modula-2 inputs.
  The emulator is an external dependency. See the [e6800 guide](../plat/e6800/README).
- Apply each `-x` language option to subsequent inputs. `-x none` restores
  suffix detection. The existing Modula-2 phase flag remains available.
- Correct direct signed and unsigned comparisons on i386 and i86 when the
  peephole optimizer is disabled.
- Link long EM procedure identifiers, keep ignored EM set operations within
  their set storage, and report local Modula-2 warnings at their declarations.
  Unused import warnings use the consuming file's location.
- Accept signed negative switch lower bounds on i80, translate console Enter
  to newline on CP/M, and provide `rename()` on the Linux libsys targets.

## Linux x86-64

Extract the SDK, set `ACKDIR` to the extracted `ack` directory, then run
`"$ACKDIR/bin/ack-check-runtime"` and `"$ACKDIR/bin/ack" --version`.
The compiler reports `0.1.0-rc.2`. The standalone EM runner has its own
package, manifest, and source identity.

Download `SHA256SUMS` with the assets you use. Run
`sha256sum --check --ignore-missing SHA256SUMS` and confirm that each
downloaded file is listed as OK. See the [release guide](RELEASING.md) for
host requirements and [the changelog](../CHANGELOG.md) for source changes.
