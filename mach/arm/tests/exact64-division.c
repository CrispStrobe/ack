#include <stdio.h>

/* Expected signed quotients truncate toward zero. Volatile operands keep the
 * divisions in the target runtime, including at the optimized setting. */
static const struct
{
    long long dividend, divisor, quotient, remainder;
} signed_cases[] = {
    { -7LL, -3LL, 2LL, -1LL },
    { -7LL, 3LL, -2LL, -1LL },
    { 7LL, -3LL, -2LL, 1LL },
    { 7LL, 3LL, 2LL, 1LL },
    { -4294967296LL, 3LL, -1431655765LL, -1LL },
    { -4294967297LL, 3LL, -1431655765LL, -2LL },
    { 4294967297LL, -3LL, -1431655765LL, 2LL },
    { -4294967297LL, -3LL, 1431655765LL, -2LL },
    { -100LL, 4294967296LL, 0LL, -100LL },
    { 4294967303LL, -4294967296LL, -1LL, 7LL },
    { (-9223372036854775807LL - 1), 1LL, (-9223372036854775807LL - 1), 0LL },
    { (-9223372036854775807LL - 1), 3LL, -3074457345618258602LL, -2LL },
    { (-9223372036854775807LL - 1), -3LL, 3074457345618258602LL, -2LL },
    { (-9223372036854775807LL - 1), (-9223372036854775807LL - 1), 1LL, 0LL },
    { 9223372036854775807LL, (-9223372036854775807LL - 1), 0LL, 9223372036854775807LL },
    { (-9223372036854775807LL - 1), 9223372036854775807LL, -1LL, -1LL },
    { -4294967296LL, -2LL, 2147483648LL, 0LL },
    { 0LL, -3LL, 0LL, 0LL },
};

static const struct
{
    unsigned long long dividend, divisor, quotient, remainder;
} unsigned_cases[] = {
    { 18446744073709551615ULL, 10ULL, 1844674407370955161ULL, 5ULL },
    { 18446744073709551615ULL, 9223372036854775809ULL, 1ULL, 9223372036854775806ULL },
    { 9223372036854775808ULL, 9223372036854775809ULL, 0ULL, 9223372036854775808ULL },
    { 1311768467463790320ULL, 4294967299ULL, 305419896ULL, 1679809416ULL },
    { 18446744073709551615ULL, 1ULL, 18446744073709551615ULL, 0ULL },
    { 0ULL, 18446744073709551615ULL, 0ULL, 0ULL },
};

int main(void)
{
    unsigned int i;

    for (i = 0; i < sizeof(signed_cases) / sizeof(signed_cases[0]); ++i)
    {
        volatile long long dividend = signed_cases[i].dividend;
        volatile long long divisor = signed_cases[i].divisor;
        if (dividend / divisor != signed_cases[i].quotient ||
            dividend % divisor != signed_cases[i].remainder)
            return i + 1;
    }

    for (i = 0; i < sizeof(unsigned_cases) / sizeof(unsigned_cases[0]); ++i)
    {
        volatile unsigned long long dividend = unsigned_cases[i].dividend;
        volatile unsigned long long divisor = unsigned_cases[i].divisor;
        if (dividend / divisor != unsigned_cases[i].quotient ||
            dividend % divisor != unsigned_cases[i].remainder)
            return i + 32;
    }

    puts("exact64 division and remainder ok");
    return 0;
}
