#!/usr/bin/env python3
"""Boot a 32 KiB Eater ROM on Py65 twice, retaining RAM on reset."""
import hashlib
import json
import sys

from py65.devices.mpu65c02 import MPU


class Bus(bytearray):
    """GPASCAL RAM/ROM and only the VIA port A output used by ACK."""

    def __init__(self, rom):
        super().__init__(65536)
        self[:0x4000] = b"\xa5" * 0x4000
        self[0x8000:] = rom
        self.writes = set()
        self.level = 1
        self.next_sample = None
        self.cpu = MPU(memory=self, pc=None)

    def __setitem__(self, addr, value):
        if isinstance(addr, slice):
            super().__setitem__(addr, value)
            return
        if addr < 0x4000:
            self.writes.add(addr)
        elif addr not in (0x7ff1, 0x7ff3):
            raise ValueError(f"unmapped write at ${addr:04x}")
        super().__setitem__(addr, value)
        if addr == 0x7ff1 and self[0x7ff3] & 2:
            level = (value >> 1) & 1
            if self.next_sample is None and self.level and not level:
                # 4800 baud at 1 MHz. Sample bit zero 1.5 bit times after
                # the start edge, then sample the rest at 208-cycle intervals.
                self.next_sample = self.cpu.processorCycles + 312
                self.bit = self.value = 0
            self.level = level

    def boot(self, max_ms):
        cpu = self.cpu
        cpu.reset()
        self.writes.clear()
        serial = bytearray()
        while cpu.processorCycles < max_ms * 1000:
            before = cpu.processorCycles
            cpu.step()
            if cpu.processorCycles <= before:
                raise ValueError(f"unsupported instruction near ${cpu.pc:04x}")
            if self.next_sample is None or cpu.processorCycles < self.next_sample:
                continue
            self.value |= self.level << self.bit
            self.bit += 1
            self.next_sample += 208
            if self.bit == 8:
                self.next_sample = None
                serial.append(self.value)
                if self.value == 4:
                    break

        heap = cpu.WordAt(0x69)
        hw = [a for a in self.writes if 0x100 <= a < 0x200]
        sw = [a for a in self.writes if heap <= a < 0x3ff0]
        return dict(eot=serial.endswith(b"\x04"), serialHex=serial.hex(),
                    cycles=cpu.processorCycles, ramBytes=len(self.writes),
                    ramSha256=hashlib.sha256(self[:0x4000]).hexdigest(), heapEnd=heap,
                    hardwareStackBytes=0x200 - min(hw, default=0x200),
                    softwareStackBytes=0x3ff0 - min(sw, default=0x3ff0))


def check_reset(rom, max_ms):
    if len(rom) != 32768 or rom[0x7ffd] < 128:
        raise ValueError("invalid Eater ROM size or reset vector")
    bus = Bus(rom)
    first = bus.boot(max_ms)
    if not first["eot"]:
        raise ValueError(f"no serial EOT within {max_ms} ms")
    if first != bus.boot(max_ms):
        raise ValueError("Py65 changed after reset")
    return first


if __name__ == "__main__":
    # The release smoke programs finish in under one simulated second.
    print(json.dumps(check_reset(sys.stdin.buffer.read(32769), 1000)))
