# Cortex-M and CrispWright audit, 20 December 2026

## ACK

[PR #470](https://github.com/CrispStrobe/ack/pull/470) was reviewed at
`441d8d8ade72949a3da4aa3083d6ee05ea9ea5ef`. Its micro:bit v1 reset now uses
the Cortex-M0 hardware's vector table at address zero without accessing
VTOR. The STM32 reset paths still relocate their vector tables.

The unit suite passed four cases for valid and malformed vector tables.
All 15 platform checks passed, including 12 boots on QEMU 11.0.2 across `microbit`,
`stm32vldiscovery`, and `netduinoplus2`. Each machine verified the vector
table, exits 42 and 48, a fault handled as exit 3, and exact console output
with data and BSS seeded to nonzero values before reset. Two micro:bit
mutation controls confirmed the test detects a missing store in either
initialization loop. The target data-model check, 34 Wasm build tests, and
42 Wasm runtime archive order checks passed.

The AVR feasibility note was reproduced. ACK instruction and relocation
bytes matched GNU AVR tools, including byte and word address carry. Both
the ACK code generator and the avr-gcc control returned 42 in avr8js
`0.21.1-bw.1`. The spike uses a GNU link and startup stub.

The recent archive changes passed 27 padding controls, both EM member
format checks and 15 member-list controls. The 811-member archive test
also linked and ran both resulting STM32F4 programs under QEMU. The audit
found that the host-width test had omitted a new dependency from #469.
[PR #471](https://github.com/CrispStrobe/ack/pull/471) adds that source to
the standalone test link. Native LP64 with UBSan and wasm32 passed the
position and overflow tests with UBSan. Both PRs merged after local
qualification while their hosted quick checks were still queued. The
release manifest and link verifier passed 35 tests.

## cw-board and CrispWright

The same ACK C workload booted on pinned LabWired `2edfa4d6` for
nRF51822, STM32F103 and STM32F407. All three printed `ack data 42 bss 0`
and reached the exit parameter block `[0x20026, 42]`. QEMU returned the
guest status. LabWired reported an unsupported operation and continued
through the guest's fallback loop. The 27-test cw-board Node suite also
passed with the released WASM engine. [WASM release](https://github.com/CrispStrobe/cw-board/releases/tag/labwired-wasm-2edfa4d6)
[Semihosting implementation](https://github.com/CrispStrobe/labwired-core/blob/2edfa4d6b225128c3e1865e1fa814ce88247353e/crates/core/src/cpu/cortex_m/semihost.rs#L14-L57)

To add LabWired as an ACK differential gate, use fw-only ELF containers
at flash `0` for nRF51822 or `0x08000000` for STM32. The nRF51822 test
uses a bare 256 KiB flash map and excludes the stock S110 application
window. Test boot and output with a bounded cycle budget, and retain
QEMU for guest exit. LabWired needs `SYS_EXIT_EXTENDED` and an exit status
on its runtime interface before it can verify that path independently.

For the Code tab, take a complete ACK Wasm package only after matching
the shipped target manifest and replaying the consumer suite. Candidate
tests should include CP/M interactive line endings, static initialized C
function pointers and the existing Pascal EM named locals and source
stepping. The scoped rc.3 package passed CP/M in C, Pascal, Modula-2 and
BASIC. For a full-package control, CrispWright staged and verified 168
files from the published `9f1cefae` package and passed all 52 consumer
tests without skips. The package matched the 26 targets advertised by
the shipping build. An [artifact-only build at the pinned rc.3 source](https://github.com/CrispStrobe/ack/actions/runs/50597062692)
was queued separately.

For Circuits, refresh the existing ACK EM BASIC and Pascal micro:bit v2
HEX fixtures from their CrispLib sources and replay GPIO, motor, sensor,
I²C and SPI journeys with the rebuilt images. All ten journeys passed
against the current production bundle in offline Chromium. A new v1 circuit target
needs a full-flash boot route and firmware with GPIO or UART support.
STM32 models likewise need a firmware and peripheral contract before
offering wired circuit support.
