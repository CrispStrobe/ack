#include <math.h>
#include <stdio.h>

static volatile double positive = INFINITY;
static volatile double negative = -INFINITY;
static volatile double unordered = NAN;
static volatile double finite = 1.5;

int main(void)
{
	/* EM22 loads IEEE binary64 into little-endian data memory. Check the
	 * initialized bytes independently of EM floating-point comparison. */
	const volatile unsigned char *p = (const volatile unsigned char *)&positive;
	const volatile unsigned char *n = (const volatile unsigned char *)&negative;
	const volatile unsigned char *q = (const volatile unsigned char *)&unordered;
	double result = finite * 2.0 + 0.125;

	if (p[7] != 0x7f || p[6] != 0xf0 || n[7] != 0xff || n[6] != 0xf0)
		return 7;
	if ((q[7] & 0x7f) != 0x7f || (q[6] & 0xf8) != 0xf8)
		return 8;
	if (result != 3.125)
		return 9;
	puts("EM22 float initializers and arithmetic OK");
	return 0;
}
