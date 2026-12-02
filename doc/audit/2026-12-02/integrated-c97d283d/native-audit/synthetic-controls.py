#!/usr/bin/env python3
"""Corruption controls for the independent i51 assembly-placement oracle.

These hand-written assembly snippets exercise the receipt checker, not a
compiler or target CPU. The normal Wasm gate separately checks real output.
"""

import importlib.util
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location("i51_output", ROOT / "scripts/test-i51-output.py")
gate = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(gate)

# The values and procedure ownership mirror the EM fixture's independent
# contract. Thunks below move one operation without changing that contract.
STRAIGHT = b""".sect .data
_stage_ram:
\t.data2 17767
\t.data2 30874
.sect .rom
.D101:
\t.data2 4660
\t.data2 22136
.D102:
\t.data2 .D101+32768+0
.sect .text
_stage_plain_address:
\tmov dptr,#_stage_ram
\tret
_stage_rom_address:
\tmov dptr,#.D101+32768+2
\tret
_stage_rom_address_minus:
\tmov dptr,#.D101+32768-2
\tret
_stage_rom_word:
\tmov dptr,#.D101+0
\tmovc a,@a+dptr
\tmovc a,@a+dptr
\tret
_stage_rom_byte:
\tmov dptr,#.D101
\tmovc a,@a+dptr
\tret
_stage_indirect_word:
\tlcall .cwin
\tret
_stage_constant_byte:
\tmov dptr,#0
\tmovc a,@a+dptr
\tret
_stage_rom_store:
\tmov dptr,#.D101+32768
\tlcall .dptrwin
\tret
_stage_rom_pointer:
\tmov dptr,#.D102+0
\tmovc a,@a+dptr
\tmovc a,@a+dptr
\tret
_stage_window_end:
\tret
"""
THUNKED = STRAIGHT.replace(b'\tmov dptr,#.D101\n\tmovc a,@a+dptr\n',
                           b'\tmov dptr,#.D101\n\tlcall .T1\n') + b""".sect .text
.T1:
\tmovc a,@a+dptr
\tret
"""


class SectionPlacement(unittest.TestCase):
    def check_all(self, assembly):
        checks = gate.code_window_checks(assembly, 'default', [])
        self.assertTrue(all(checks.values()), checks)

    def test_straight_line_and_called_thunk(self):
        for assembly in (STRAIGHT, THUNKED):
            with self.subTest(thunked=assembly is THUNKED):
                self.check_all(assembly)

    def test_shared_suffix_and_tail_jump_keep_procedure_ownership(self):
        shared = THUNKED.replace(b'\tlcall .T1\n', b'\tlcall .T2\n')
        shared = shared.replace(b'.T1:\n', b'.T1:\n\tnop\n.T2:\n')
        self.check_all(shared)
        tail = STRAIGHT.replace(b'\tlcall .dptrwin\n', b'\tlcall .T1\n')
        self.check_all(tail + b'.sect .text\n.T1:\n\tljmp .dptrwin\n')

    def test_wrong_section_before_called_thunk_is_not_hidden(self):
        for section in (b'.rom', b'.data', b'.bss', b'.idata', b'.ibss'):
            with self.subTest(section=section):
                corrupted = THUNKED.replace(b'.sect .text\n.T1:\n',
                    b'.sect .text\n.sect ' + section + b'\n.T1:\n')
                checks = gate.code_window_checks(corrupted, 'default', [])
                self.assertFalse(checks.pop('instructionsInText'))
                self.assertTrue(all(checks.values()), checks)

    def test_uncalled_thunk_in_wrong_section_is_still_checked(self):
        corrupted = THUNKED + b'.sect .bss\n.T2:\n\tclr a\n\tret\n'
        checks = gate.code_window_checks(corrupted, 'default', [])
        self.assertFalse(checks.pop('instructionsInText'))
        self.assertTrue(all(checks.values()), checks)

    def test_procedure_in_wrong_section_is_still_rejected(self):
        corrupted = STRAIGHT.replace(b'_stage_window_end:\n',
                                     b'.sect .data\n_stage_window_end:\n')
        self.assertFalse(gate.code_window_checks(corrupted, 'default', [])['instructionsInText'])


if __name__ == '__main__':
    unittest.main()
