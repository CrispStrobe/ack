/* One source for both compilers: ACK (z80bench libsys) and SDCC -mz80. */
#ifdef __SDCC
__sfr __at 0x00 port0;
static unsigned char shadow;
#define OUT(v) (shadow = (unsigned char)(v), port0 = shadow)
#define IN() (port0)
#define LATCH() (shadow)
#else
#include <z80bench.h>
#define OUT(v) bench_out((unsigned char)(v))
#define IN() bench_in()
#define LATCH() bench_latch()
#endif

/* 16-bit and 32-bit values as bytes, low byte first. */
#define OUT16(v) do { unsigned int w16_ = (unsigned int)(v); OUT(w16_); OUT(w16_ >> 8); } while (0)
#define OUT32(v) do { unsigned long w32_ = (unsigned long)(v); \
	OUT16(w32_); OUT16(w32_ >> 16); } while (0)
