"""Encode one straight-line SSA module for the upstream 8-bit TinyGPU."""
from collections import Counter

from xdsl.dialects import arith
from xdsl.dialects.builtin import ModuleOp, i8

from .dialect import GlobalId, Load, Store


def encode(module: ModuleOp) -> list[int]:
    module.verify()
    ops = list(module.ops)
    uses = Counter(value for op in ops for value in op.operands)
    registers = {}
    free = set(range(13))
    words = []
    alu = {arith.AddiOp: 3, arith.SubiOp: 4, arith.MuliOp: 5, arith.DivUIOp: 6}
    for op in ops:
        if any(value.type != i8 for value in (*op.operands, *op.results)):
            raise ValueError("TinyGPU requires i8 values")
        src = [registers[value] for value in op.operands]
        # Inputs are read before the destination is written on this ISA.
        for value in op.operands:
            uses[value] -= 1
            if uses[value] == 0:
                free.add(registers.pop(value))
        if isinstance(op, Store):
            words.append(0x8000 | src[0] << 4 | src[1])
            continue
        if not free:
            raise ValueError("kernel exceeds 13 writable registers")
        dst = min(free)
        if isinstance(op, GlobalId):
            words.extend([0x50DE | dst << 8, 0x300F | dst << 8 | dst << 4])
        elif isinstance(op, arith.ConstantOp):
            words.append(0x9000 | dst << 8 | (op.value.value.data & 255))
        elif isinstance(op, Load):
            words.append(0x7000 | dst << 8 | src[0] << 4)
        elif type(op) in alu:
            words.append(alu[type(op)] << 12 | dst << 8 | src[0] << 4 | src[1])
        else:
            raise ValueError(f"unsupported TinyGPU operation {op.name}")
        result = op.results[0]
        if uses[result]:
            free.remove(dst)
            registers[result] = dst
    words.append(0xF000)
    if len(words) > 256:
        raise ValueError("unrolled kernel exceeds 256 instruction words")
    return words
