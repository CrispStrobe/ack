#!/usr/bin/env python3
"""Host-independent tests of Darwin's assembly adapter."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'plat/osxarm64'))
from darwin import macho_syntax


TABLE = '.sect .rom\n\t.align 8\n.D1:\n\t.data8 .switch_I9+0\n\t.data4 0x00000000\n'
MARK = '// ACK lowered switch: .D1\n'
CODE = '.sect .text\n.switch_I9:\n\tret\n'


class AdapterTest(unittest.TestCase):
    def convert(self, code):
        return macho_syntax(code, require_page_pairs=False)

    def test_lowered_descriptor_is_not_emitted(self):
        code = TABLE + MARK + '.extern _main\n\n' + CODE + '.D10:\n'
        result = self.convert(code)
        self.assertNotIn('.D1:', result)
        self.assertIn('.D10:', result)
        self.assertIn('.switch_I9:', result)
        self.assertIn('.globl _main\n', result)

    def test_referenced_descriptor_keeps_layout(self):
        for reference in ('\t.data8 .D1+0\n', '.alias = .D1\n', '.extern .D1\n',
                          'adrp x0, .D1\nadd x0, x0, :lo12:.D1\n'):
            with self.subTest(reference=reference):
                result = self.convert(TABLE + CODE + MARK + reference)
                self.assertIn('.D1:\n\t.quad .switch_I9+0\n\t.long 0x00000000\n', result)

    def test_unmarked_or_non_descriptor_data_survives(self):
        self.assertIn('.D1:', self.convert(TABLE + CODE))
        self.assertIn('.D1:', self.convert(TABLE + '\t.ascii "other"\n' + CODE + MARK))

    def test_float_literals(self):
        self.assertEqual(self.convert('\t.dataf4 "1.25"\n\t.dataf8 "-0.0"\n'),
                         '\t.float 1.25\n\t.double -0.0\n')


if __name__ == '__main__':
    unittest.main()
