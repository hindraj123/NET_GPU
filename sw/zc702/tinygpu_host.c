#include "tinygpu_host.h"

enum {
    CONTROL=0x00, STATUS=0x04, THREAD_COUNT=0x08,
    CYCLE_COUNT=0x0c, RETIRED=0x10, FETCH=0x14, WAIT=0x18,
    INSTRUCTION_READS=0x20, DATA_READS=0x24, DATA_WRITES=0x28,
    PROGRAM_BASE=0x100, DATA_BASE=0x200
};

static volatile uint32_t *regs(void) { return (volatile uint32_t *)TINYGPU_BASE; }
static void barrier(void) { __asm__ volatile("dmb sy" ::: "memory"); }

void tinygpu_load_program(const uint16_t *program, uint32_t words) {
    volatile uint32_t *r=regs();
    for (uint32_t i=0; i<words && i<256; i++)
        *(volatile uint32_t *)((uintptr_t)r + PROGRAM_BASE + 2u*i) = program[i];
    barrier();
}

void tinygpu_load_data(const uint8_t *data, uint32_t bytes) {
    volatile uint32_t *r=regs();
    for (uint32_t i=0; i<bytes && i<256; i+=4) {
        uint32_t v=0; for (uint32_t b=0; b<4 && i+b<bytes; b++) v|=(uint32_t)data[i+b]<<(8*b);
        r[(DATA_BASE/4)+(i/4)]=v;
    }
    barrier();
}

int tinygpu_launch(uint8_t threads) {
    volatile uint32_t *r=regs();
    if (r[STATUS/4]&1u || threads==0) return -1;
    r[THREAD_COUNT/4]=threads; barrier(); r[CONTROL/4]=1; return 0;
}

int tinygpu_wait(uint32_t timeout_cycles) {
    volatile uint32_t *r=regs();
    while (timeout_cycles--) { uint32_t s=r[STATUS/4]; if (s&4u) return -2; if (s&2u) return 0; }
    tinygpu_abort(); return -1;
}

void tinygpu_read_data(uint8_t *data, uint32_t bytes) {
    volatile uint32_t *r=regs();
    for (uint32_t i=0; i<bytes && i<256; i+=4) { uint32_t v=r[(DATA_BASE/4)+(i/4)]; for(uint32_t b=0;b<4 && i+b<bytes;b++) data[i+b]=(uint8_t)(v>>(8*b)); }
}

void tinygpu_read_counters(struct tinygpu_counters *o) {
    volatile uint32_t *r=regs(); o->cycles=r[CYCLE_COUNT/4]; o->retired=r[RETIRED/4]; o->fetch=r[FETCH/4]; o->wait=r[WAIT/4];
    o->instruction_reads=r[INSTRUCTION_READS/4]; o->data_reads=r[DATA_READS/4]; o->data_writes=r[DATA_WRITES/4];
}

void tinygpu_abort(void) { regs()[CONTROL/4]=2; barrier(); }
