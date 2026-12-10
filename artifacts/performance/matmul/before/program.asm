MUL r0, r13, r14
ADD r0, r0, r15
CONST r1, 4
DIV r2, r0, r1
MUL r1, r2, r1
SUB r1, r0, r1
CONST r3, 4
MUL r2, r2, r3
CONST r3, 0
CONST r4, 0
ADD r4, r2, r4
CONST r5, 16
ADD r5, r1, r5
LDR r4, r4
LDR r5, r5
MUL r4, r4, r5
ADD r3, r3, r4
CONST r4, 1
ADD r4, r2, r4
CONST r5, 20
ADD r5, r1, r5
LDR r4, r4
LDR r5, r5
MUL r4, r4, r5
ADD r3, r3, r4
CONST r4, 2
ADD r4, r2, r4
CONST r5, 24
ADD r5, r1, r5
LDR r4, r4
LDR r5, r5
MUL r4, r4, r5
ADD r3, r3, r4
CONST r4, 3
ADD r2, r2, r4
CONST r4, 28
ADD r1, r1, r4
LDR r2, r2
LDR r1, r1
MUL r1, r2, r1
ADD r1, r3, r1
CONST r2, 32
ADD r0, r0, r2
STR r0, r1
RET
