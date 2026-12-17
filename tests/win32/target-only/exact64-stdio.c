#include <stdio.h>

#define UNSIGNED_MAX 18446744073709551615ULL
#define SIGNED_MIN (-9223372036854775807LL - 1LL)
#define PAST_DOUBLE_PRECISION 9007199254740993ULL
#define MIXED_BYTES 0x0123456789abcdefULL

int main(void)
{
	static const char text[] =
	    "18446744073709551615 -9223372036854775808 9007199254740993 0123456789abcdef!";
	unsigned long long maximum, exact, mixed;
	long long minimum;
	int consumed = -1;

	printf("%llu %lld %llu %016llx\n",
	    UNSIGNED_MAX, SIGNED_MIN, PAST_DOUBLE_PRECISION, MIXED_BYTES);

	if (sscanf(text, "%llu %lld %llu %llx%n",
	    &maximum, &minimum, &exact, &mixed, &consumed) != 4 ||
	    consumed != sizeof(text) - 2 || text[consumed] != '!')
		return 1;
	if (maximum != UNSIGNED_MAX || minimum != SIGNED_MIN ||
	    exact != PAST_DOUBLE_PRECISION || mixed != MIXED_BYTES)
		return 2;

	printf("%016llX %lld\n", mixed, minimum);
	return 0;
}
