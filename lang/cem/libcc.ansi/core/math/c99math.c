/*
 * c99math.c - small C99 math additions
 */

#include <math.h>
#include <float.h>
#include <ack/config.h>

#if ACKCONF_WANT_FLOAT

double
trunc(double x)
{
	return x < 0 ? ceil(x) : floor(x);
}

double
round(double x)
{
	double r;

	if (x < 0)
	{
		r = ceil(x);
		if (r - x >= 0.5)
			r -= 1.0;
	}
	else
	{
		r = floor(x);
		if (x - r >= 0.5)
			r += 1.0;
	}
	return r;
}

double
fmax(double x, double y)
{
	if (__IsNan(x))
		return y;
	if (__IsNan(y))
		return x;
	return x > y ? x : y;
}

double
fmin(double x, double y)
{
	if (__IsNan(x))
		return y;
	if (__IsNan(y))
		return x;
	return x < y ? x : y;
}

double
log2(double x)
{
	return log(x) / 0.69314718055994530941723212145817657;
}

double
cbrt(double x)
{
	if (x < 0)
		return -pow(-x, 1.0 / 3.0);
	return pow(x, 1.0 / 3.0);
}

int
__IsInf(double x)
{
	if (x > DBL_MAX)
		return 1;
	if (x < -DBL_MAX)
		return -1;
	return 0;
}

int
__SignBit(double x)
{
	float f = x;
	return (*((long*)&f) & 0x80000000L) != 0;
}

#endif
