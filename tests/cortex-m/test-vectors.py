#!/usr/bin/env python3
"""Unit tests for raw Cortex-M image vector validation."""

from pathlib import Path
import runpy
import struct
import unittest

harness = runpy.run_path(str(Path(__file__).with_name("run-tests.py")))
validate_vectors = harness["validate_vectors"]


class VectorTests(unittest.TestCase):
    def make_image(self, flash, stack, **overrides):
        words = [stack, flash + 65] + [flash + 67] * 14
        for index, value in overrides.items():
            words[int(index)] = value
        return struct.pack("<16I", *words) + b"\0" * 8

    def test_board_layouts(self):
        for board, (_, flash, stack) in harness["BOARDS"].items():
            with self.subTest(board=board):
                validate_vectors(self.make_image(flash, stack), flash, stack)

    def test_truncated_image(self):
        with self.assertRaisesRegex(ValueError, "image is only 64 bytes"):
            validate_vectors(bytes(64), 0, 0x20004000)

    def test_wrong_stack_pointer(self):
        with self.assertRaisesRegex(ValueError, "initial SP"):
            validate_vectors(self.make_image(0, 0x20002000), 0, 0x20004000)

    def test_invalid_handlers(self):
        flash, stack = 0x08000000, 0x20002000
        for index, value in ((1, flash + 64), (1, flash + 1), (2, flash + 73), (15, 65)):
            with self.subTest(index=index, value=value):
                image = self.make_image(flash, stack, **{str(index): value})
                with self.assertRaisesRegex(ValueError, f"vector {index}"):
                    validate_vectors(image, flash, stack)


if __name__ == "__main__":
    unittest.main()
