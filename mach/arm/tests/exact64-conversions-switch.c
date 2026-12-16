#include <stdio.h>

static volatile signed char byte = -127;
static volatile short half = -32767;

static int dense(long long value)
{
	switch (value) {
	case -4294967298LL: return 1;
	case -4294967297LL: return 2;
	case -4294967295LL: return 4;
	case -4294967294LL: return 5;
	default: return 0;
	}
}

static int sparse(unsigned long long value)
{
	switch (value) {
	case 1ULL: return 1;
	case 0x100000001ULL: return 2;
	case 0x8000000000000001ULL: return 3;
	default: return 0;
	}
}

int main(void)
{
	if ((long long)byte != -127LL || (long long)half != -32767LL)
		return 1;

	if (dense(-4294967299LL) || dense(-4294967298LL) != 1
		|| dense(-4294967297LL) != 2 || dense(-4294967296LL)
		|| dense(-4294967295LL) != 4 || dense(-4294967294LL) != 5
		|| dense(-4294967293LL) || dense(-8589934594LL))
		return 2;

	if (sparse(1ULL) != 1 || sparse(0x100000001ULL) != 2
		|| sparse(0x8000000000000001ULL) != 3 || sparse(0x200000001ULL))
		return 3;

	puts("exact64 narrow conversions and switches ok");
	return 0;
}
