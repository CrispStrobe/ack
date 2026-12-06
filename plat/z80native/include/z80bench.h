#ifndef _Z80BENCH_H
#define _Z80BENCH_H

/* The Z80 bench has one I/O port, port 0: writes go to an 8-bit output
 * latch (LEDs), reads come from an 8-bit input buffer (switches).
 * The latch is write-only; bench_latch() returns the last value written. */

extern void bench_out(unsigned char value);
extern unsigned char bench_in(void);
extern unsigned char bench_latch(void);

/* Stops the CPU (interrupts off, HALT). Does not return. */
extern void bench_halt(void);

#endif
