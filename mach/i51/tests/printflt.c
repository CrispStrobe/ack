/* printf's %e %f %g on the i51 platforms (I51-PLAN M3.27): linked without
 * -fp, because this file passes floating values to sprintf (the compiler's
 * -F; lang/cem/libcc.ansi/core/printf/fltfmt.c). The expected strings are
 * glibc's for the same single-precision values; a failing case
 * reports 0x100 + its index. */
#include <stdio.h>
#include <string.h>
#include "test.h"

static char buf[48];
static union {
	unsigned long l;
	float f;
} u;

/* format, the value's bits, glibc's string */
static const struct {
	const char* fmt;
	unsigned long bits;
	const char* s;
} t[] = {
	{ "%f", 0x3fc00000UL, "1.500000" },
	{ "%.2f", 0xc0100000UL, "-2.25" },
	{ "%e", 0x4640e6b6UL, "1.234568e+04" },
	{ "%g", 0x38d1b717UL, "0.0001" },
	{ "%g", 0x4640e6b6UL, "12345.7" },
	{ "%.0f", 0x3f000000UL, "0" },
	{ "%.0f", 0x40200000UL, "2" },
	{ "%.1f", 0x3eb33333UL, "0.3" },
	{ "%#.0f", 0x40400000UL, "3." },
	{ "%+08.2f", 0x40490fd0UL, "+0003.14" },
	{ "%-9.3e|", 0xbf800000UL, "-1.000e+00|" },
	{ "% .4E", 0x66fef4f9UL, " 6.0200E+23" },
	{ "%G", 0x3727c5acUL, "1E-05" },
	{ "%g", 0x49742400UL, "1e+06" },
	{ "%#g", 0x3f800000UL, "1.00000" },
	{ "%.3g", 0x411ffe5dUL, "10" },
	{ "%e", 0x00000001UL, "1.401298e-45" },
	{ "%.10f", 0x3dcccccdUL, "0.1000000015" },
	{ "%.0f", 0x7f7fffffUL, "340282346638528859811704183484516925440" },
	{ "%07.1f", 0x80000000UL, "-0000.0" },
	{ "%f", 0x7f800000UL, "inf" },
	{ "%-5F|", 0xff800000UL, "-INF |" },
	{ "%05f", 0x7fc00000UL, "  nan" },
};

int main(void)
{
	unsigned char i;

	for (i = 0; i < sizeof(t) / sizeof(t[0]); i++)
	{
		u.l = t[i].bits;
		if (sprintf(buf, t[i].fmt, u.f) != strlen(t[i].s)
		    || strcmp(buf, t[i].s) != 0)
			fail(0x100 + i);
	}
	/* with integers and widths around them */
	u.l = 0x3fc00000UL; /* 1.5 */
	ASSERT(sprintf(buf, "%d:%6.2f:%ld:%s", -3, u.f, 70000L, "x") == 17
	    && strcmp(buf, "-3:  1.50:70000:x") == 0);
	finished();
	return 0;
}
