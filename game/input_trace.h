#ifndef VIBES_INPUT_TRACE_H
#define VIBES_INPUT_TRACE_H
#include <stdint.h>
void input_trace_init(void);
void input_trace_tick(void);
void input_trace_event(uint32_t raw, uint32_t translated);
void input_trace_save(uint32_t exit_event);
#endif
