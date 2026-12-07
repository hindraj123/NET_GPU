"""Functional byte-ISA execution with addresses grouped by block and instruction."""
from collections import defaultdict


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
