/* printf/scanf of floats and strtod on the i51 platforms (I51-PLAN
 * M3.10): the float conversions are in libfp.a, linked with -fp.
 * i51-suite flags: -fp */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "test.h"

static char buf[24];
float half = 0.5f, big = 12345.678f, small = 0.0001f, neg = -2.25f;

#define FMT(f, v, s) do { sprintf(buf, f, v); ASSERT(strcmp(buf, s) == 0); } while (0)

int main(void)
{
	float x;

	FMT("%f", 1.5, "1.500000");
	FMT("%.2f", neg, "-2.25");
	FMT("%e", big, "1.234568e+04");
	FMT("%g", small, "0.0001");
	FMT("%g", big, "12345.7");
	FMT("%.3f", half, "0.500");
	FMT("%5.1f", 3.0, "  3.0");
	FMT("%f", 0.0, "0.000000");
	ASSERT(strtod("3.25", NULL) == 3.25f);
	ASSERT(atof("-1e10") == -1e10f);
	ASSERT(strtod("0.1", NULL) == 0.1f);
	ASSERT(sscanf("6.5", "%f", &x) == 1 && x == 6.5f);
	finished();
	return 0;
}
