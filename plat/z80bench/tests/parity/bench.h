/* One source for several builds: ACK z80bench, ACK em22 (run by util/emvm),
 * the mach/i51 platforms, SDCC -mz80 and SDCC -mmcs51. On em22 and i51 the port is the
 * console: output is fd 1, and
 * input is read from fd 0. */
#if defined(__SDCC_mcs51)
/* SDCC for the 8051 (scripts/i51-sweep.py): the UART, as on i51. */
#include "unistd.h"
static unsigned char shadow;
static unsigned char em_in(void)
{
	unsigned char c = 0;
	read(0, &c, 1);
	return c;
}
#define OUT(v) (shadow = (unsigned char)(v), write(1, &shadow, 1))
#define IN() em_in()
#define LATCH() (shadow)
#elif defined(__SDCC)
__sfr __at 0x00 port0;
static unsigned char shadow;
#define OUT(v) (shadow = (unsigned char)(v), port0 = shadow)
#define IN() (port0)
#define LATCH() (shadow)
#elif defined(__em22) || defined(__i51)
#include <unistd.h>
static unsigned char shadow;
static unsigned char em_in(void)
{
	unsigned char c = 0;
	read(0, &c, 1);
	return c;
}
#define OUT(v) (shadow = (unsigned char)(v), write(1, &shadow, 1))
#define IN() em_in()
#define LATCH() (shadow)
#else
#include <z80bench.h>
#define OUT(v) bench_out((unsigned char)(v))
#define IN() bench_in()
#define LATCH() bench_latch()
#endif

/* Constant tables: in code memory on the i51 platforms (<i51code.h>),
 * plain const arrays elsewhere. */
#if defined(__i51)
#include <i51code.h>
#else
#define CODE_TABLE(type, name) const type name
#define CODE_READ8(name, i) ((name)[i])
#define CODE_READ16(name, i) ((name)[i])
#endif

/* 16-bit and 32-bit values as bytes, low byte first. */
#define OUT16(v) do { unsigned int w16_ = (unsigned int)(v); OUT(w16_); OUT(w16_ >> 8); } while (0)
#define OUT32(v) do { unsigned long w32_ = (unsigned long)(v); \
	OUT16(w32_); OUT16(w32_ >> 16); } while (0)
