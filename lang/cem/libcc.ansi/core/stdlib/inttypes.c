/*
 * inttypes.c - greatest-width integer functions
 */

#include <inttypes.h>
#include <stdlib.h>

intmax_t
imaxabs(intmax_t j)
{
	return j >= 0 ? j : -j;
}

imaxdiv_t
imaxdiv(intmax_t numer, intmax_t denom)
{
	imaxdiv_t r;

	r.quot = numer / denom;
	r.rem = numer % denom;

	if (r.rem != 0 && (numer > 0) != (r.rem > 0))
	{
		r.quot++;
		r.rem -= denom;
	}

	return r;
}

intmax_t
strtoimax(const char* nptr, char** endptr, int base)
{
#if _EM_LSIZE == 8
	return (intmax_t)strtol(nptr, endptr, base);
#elif _EM_LLSIZE == 8
	return (intmax_t)strtoll(nptr, endptr, base);
#else
	return (intmax_t)strtol(nptr, endptr, base);
#endif
}

uintmax_t
strtoumax(const char* nptr, char** endptr, int base)
{
#if _EM_LSIZE == 8
	return (uintmax_t)strtoul(nptr, endptr, base);
#elif _EM_LLSIZE == 8
	return (uintmax_t)strtoull(nptr, endptr, base);
#else
	return (uintmax_t)strtoul(nptr, endptr, base);
#endif
}
