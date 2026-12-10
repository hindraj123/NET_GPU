MUL r0, r13, r14
ADD r0, r0, r15
CONST r1, 2
MUL r1, r0, r1
CONST r2, 4
MUL r0, r0, r2
CONST r2, 24
ADD r0, r0, r2
LDR r2, r1
CONST r3, 1
ADD r1, r1, r3
LDR r1, r1
LDR r3, r2
STR r0, r3
CONST r3, 1
ADD r3, r1, r3
LDR r3, r3
CONST r4, 1
ADD r4, r0, r4
STR r4, r3
CONST r3, 1
ADD r2, r2, r3
LDR r2, r2
CONST r3, 2
ADD r3, r0, r3
STR r3, r2
LDR r1, r1
CONST r2, 3
ADD r0, r0, r2
STR r0, r1
RET
