#ifndef TINYGPU_HOST_H
#define TINYGPU_HOST_H
#include <stdint.h>

/* Set this to the address assigned to the AXI4-Lite peripheral in Vivado. */
#ifndef TINYGPU_BASE
#define TINYGPU_BASE 0x43C00000u
#endif

struct tinygpu_counters {
    uint32_t cycles, retired, fetch, wait;
    uint32_t instruction_reads, data_reads, data_writes;
};

void tinygpu_load_program(const uint16_t *program, uint32_t words);
void tinygpu_load_data(const uint8_t *data, uint32_t bytes);
int tinygpu_launch(uint8_t threads);
int tinygpu_wait(uint32_t timeout_cycles);
void tinygpu_read_data(uint8_t *data, uint32_t bytes);
void tinygpu_read_counters(struct tinygpu_counters *out);
void tinygpu_abort(void);

#endif
