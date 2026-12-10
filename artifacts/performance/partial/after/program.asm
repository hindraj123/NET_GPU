MUL r0, r13, r14
ADD r0, r0, r15
CONST r1, 30
ADD r1, r0, r1
LDR r2, r0
CONST r3, 5
ADD r0, r0, r3
LDR r0, r0
LDR r3, r2
STR r1, r3
CONST r3, 10
ADD r3, r0, r3
LDR r3, r3
CONST r4, 5
ADD r4, r1, r4
STR r4, r3
CONST r3, 10
ADD r2, r2, r3
LDR r2, r2
CONST r3, 10
ADD r3, r1, r3
STR r3, r2
LDR r0, r0
CONST r2, 15
ADD r1, r1, r2
STR r1, r0
RET
