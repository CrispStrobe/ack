#ifndef EMVM_HOSTIO_H
#define EMVM_HOSTIO_H

#include <stdint.h>

/* Optional POSIX/Emscripten host profile. The embedded UART core does not
 * depend on these services. The monitor hook returns 0 for an unknown call,
 * 1 for a handled call, or -1 for an invalid VM stack frame. */
void emvm_host_begin(int trace);
void emvm_host_end(void);
int emvm_host_monitor(uint16_t call, uint8_t *memory, uint16_t memory_size,
                      uint16_t *stack_pointer);
int emvm_host_ioctl(int fd, int request, uint8_t *bytes);

#endif
