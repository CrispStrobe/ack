#!/usr/bin/env python3
"""Keep the Pascal capacity exception narrower than ordinary test failures."""
import importlib.util
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location('i51_suite', ROOT / 'scripts/i51-suite.py')
SUITE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(SUITE)


class CapacityClassification(unittest.TestCase):
    def test_exact_declared_pascal_heap_exhaustion(self):
        # Actual UART bytes from the previously excluded newdispose program.
        self.assertTrue(SUITE.expected_pascal_heap_limit(
            'p', b': error number 17\n\x12', b'', True))

    def test_unrelated_failures_are_not_capacity_exclusions(self):
        cases = [
            ('undeclared', 'p', b': error number 17\n\x12', b'', False),
            ('c', 'c', b': error number 17\n\x12', b'', True),
            ('modula2', 'mod', b': error number 17\n\x12', b'', True),
            ('bare-status', 'p', b'\x12', b'', True),
            ('wrong-trap', 'p', b': error number 16\n\x12', b'', True),
            ('wrong-status', 'p', b': error number 17\n\x13', b'', True),
            ('missing-status', 'p', b': error number 17\n', b'', True),
            ('assertion-failure', 'p', b'@@FAIL\n: error number 17\n\x12', b'', True),
            ('trailing-output', 'p', b': error number 17\n\x12x', b'', True),
            ('runner-error', 'p', b': error number 17\n\x12', b'error', True),
            ('ordinary-success', 'p', b'@@FINISHED\n\0', b'', True),
        ]
        for name, language, stdout, stderr, declared in cases:
            with self.subTest(name=name):
                self.assertFalse(SUITE.expected_pascal_heap_limit(
                    language, stdout, stderr, declared))


if __name__ == '__main__':
    unittest.main()
