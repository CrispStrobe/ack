# ACK 0.1.0-rc.3 — draft release notes

ACK 0.1.0-rc.3 updates the Windows installer, adds an experimental STM32F4
target, and fixes archive updates and compiler symbol handling.

## Changes since rc.2

- The Windows compiler accepts backslashes in `ACKDIR`. The uninstaller
  removes the Windows Installed Apps entry.
- `ack -mstm32f4` builds a raw flash image for QEMU's Cortex-M4
  `netduinoplus2` machine. The C runtime uses semihosting for console output
  and exit status. See the [STM32F4 guide](../plat/stm32f4/README).
- Pascal procedures named `malloc` or `free` no longer collide with C runtime
  calls. The C frontend rejects function-pointer initializers with offsets.
- The MC6800 backend relocates high and low address bytes in byte operands.
- `aal -u` compares the actual archived member's timestamp. Archive dates
  clamp to the signed on-disk range, which preserves existing negative
  dates. Failed replacement sources leave existing members in place, and
  `aal p` can print multiple members.
- The compact EM and object-tool manual pages clarify diagnostic line
  numbering and file format support.

## Package verification

The compiler reports `0.1.0-rc.3`. Download `SHA256SUMS` with the assets you
use and verify the downloaded files. The [release guide](RELEASING.md) covers
host requirements, extraction and runtime checks. See the
[changelog](../CHANGELOG.md) for source changes.
