"""Synthetic compiler regressions using a functional instruction decoder."""
import unittest
from collections import defaultdict

from xdsl.context import Context
from xdsl.dialects.arith import Arith
from xdsl.dialects.builtin import Builtin
from xdsl.parser import Parser

from tinygpu.backend import encode
from tinygpu.dialect import TinyGPU
from tinygpu.frontend import lower_matmul


def execute(words, memory, threads):
    trace = defaultdict(list)
    for tid in range(threads):
        regs = [0] * 13 + [tid // 4, 4, tid % 4]
        for pc, word in enumerate(words):
            op, dst = word >> 12, (word >> 8) & 15
            a, b = regs[word >> 4 & 15], regs[word & 15]
            if op == 15:
                break
            if op in (7, 8):
                trace[tid // 4, pc].append(a)
            if op == 8:
                memory[a] = b
                continue
            if op == 7:
                value = memory[a]
            elif op == 9:
                value = word & 255
            elif op == 3:
                value = a + b
            elif op == 4:
                value = a - b
            elif op == 5:
                value = a * b
            elif op == 6:
                value = a // b
            else:
                raise AssertionError(f"unknown instruction {word:04x}")
            regs[dst] = value & 255
        else:
            raise AssertionError("missing RET")
    return trace


class MatmulTests(unittest.TestCase):
    def check_kernel(self, m, k, n):
        a = bytes((13 * i + 2) % 256 for i in range(m * k))
        b = bytes((5 * i + 7) % 256 for i in range(k * n))
        expected = bytes(sum(a[r*k+t] * b[t*n+c] for t in range(k)) % 256
                         for r in range(m) for c in range(n))
        base = len(a) + len(b)
        memory = bytearray(a + b) + bytearray(256 - base)
        words = encode(lower_matmul(m, k, n))
        trace = execute(words, memory, m * n)
        self.assertEqual(memory[:base], a + b)
        self.assertEqual(memory[base:base+m*n], expected)
        self.assertFalse(any(memory[base+m*n:]))
        return trace

    def test_rectangular_and_partial_blocks(self):
        for shape in [(1, 1, 1), (2, 5, 3), (5, 2, 7), (1, 1, 127)]:
            with self.subTest(shape=shape):
                self.check_kernel(*shape)

    def test_4x4_lane_addresses(self):
        trace = self.check_kernel(4, 4, 4)
        for row in range(4):
            accesses = [addresses for (block, _), addresses in trace.items() if block == row]
            expected = []
            for k in range(4):
                expected.extend([[4 * row + k] * 4, list(range(16+4*k, 20+4*k))])
            self.assertEqual(accesses, expected + [list(range(32+row*4, 36+row*4))])

    def test_dialect_round_trip(self):
        ctx = Context()
        for dialect in (Builtin, Arith, TinyGPU):
            ctx.load_dialect(dialect)
        module = lower_matmul(2, 3, 4)
        self.assertEqual(encode(module), encode(Parser(ctx, str(module)).parse_module()))

    def test_limits(self):
        for shape in [(0, 2, 3), (16, 16, 16), (1, 32, 1)]:
            with self.subTest(shape=shape), self.assertRaises(ValueError):
                encode(lower_matmul(*shape))
