MUL r0, r13, r14
ADD r0, r0, r15
CONST r1, 16
CONST r2, 32
ADD r1, r0, r1
ADD r2, r0, r2
LDR r0, r0
LDR r1, r1
ADD r0, r0, r1
STR r2, r0
RET
