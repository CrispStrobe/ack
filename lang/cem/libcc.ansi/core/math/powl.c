/*
 * C99 long-double power. ACK's long double is represented as double on
 * current targets, so delegate to the double implementation.
 */
#include <math.h>

long double
powl(long double x, long double y)
{
	return (long double)pow((double)x, (double)y);
}
