MUL r0, r13, r14
ADD r0, r0, r15
CONST r1, 248
CONST r2, 3
ADD r1, r0, r1
MUL r1, r1, r2
SUB r1, r1, r0
DIV r1, r1, r2
STR r0, r1
RET
