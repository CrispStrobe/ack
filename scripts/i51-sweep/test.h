/* tests/plat/lib/test.h for SDCC -mmcs51 (scripts/i51-sweep.py): the same
 * interface, written to the STC12 UART, so that SDCC builds of the plat
 * tests can be run on emu8051-stc next to ACK's. */
#ifndef TEST_H
#define TEST_H

#include <stdint.h>
#include "unistd.h"

extern void finished(void);
extern void writehex(unsigned int code);
extern void fail(unsigned int code);

#define ASSERT(condition) \
    do { if (!(condition)) fail(__LINE__); } while(0)

#endif
