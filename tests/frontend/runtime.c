#include <math.h>
#include <stddef.h>
#include <stdio.h>

/* This suite runs on the IEEE, 32-bit linux386 and linux68k targets.
 * Inspect the representation: an incorrect NaN comparison implementation
 * must not hide a constant-folding failure.
 */
typedef char infinity_has_float_type[sizeof(INFINITY) == sizeof(float) ? 1 : -1];
typedef char nan_has_float_type[sizeof(NAN) == sizeof(float) ? 1 : -1];
typedef char overflow_comparison_has_int_type[
    sizeof(1.0e309 > 1.0) == sizeof(int) ? 1 : -1];

static int failures;
/* Small values remain constant even when the destination is eight bytes. */
static long long small_signed = (long long)-123.75;
static unsigned long long small_unsigned = (unsigned long long)123.75;
/* These previously failed as nonconstant static initializers. */
static double static_nan = NAN;
static double static_inf = INFINITY;
static double static_invalid = 0.0 / 0.0;
static double static_divzero = 1.0 / 0.0;
static int nan_equal = NAN == NAN;
static int nan_unequal = NAN != NAN;
static int nan_less = NAN < 0.0;
static int nan_greater = NAN > 0.0;
static int nan_lesseq = NAN <= 0.0;
static int nan_greatereq = NAN >= 0.0;
static int nan_true = NAN ? 7 : 9;
static int nan_not = !NAN;
static int zero_false = -0.0 ? 7 : 9;
/* Unevaluated and unselected conversions do not need an integral value. */
static unsigned int int_size = sizeof((int)NAN);
static int selected = 0 ? (int)INFINITY : 37;
static int short_or = NAN || (int)INFINITY;
static int short_and = -0.0 && (int)NAN;

static void check(int ok, int line)
{
    if (!ok) {
        printf("frontend failure at line %d\n", line);
        ++failures;
    }
}

#define CHECK(ok) check((ok), __LINE__)

static int classification(double value)
{
    union { double value; unsigned long words[2]; } bits;
    union { unsigned long value; unsigned char bytes[4]; } order;
    unsigned long high, low;

    order.value = 1;
    bits.value = value;
    high = bits.words[order.bytes[0] ? 1 : 0];
    low = bits.words[order.bytes[0] ? 0 : 1];
    if ((high & 0x7ff00000UL) != 0x7ff00000UL)
        return 0; /* finite */
    if ((high & 0x000fffffUL) || low)
        return 2; /* NaN */
    return high & 0x80000000UL ? -1 : 1; /* signed infinity */
}

int main(void)
{
    double d;
    float f;
    char utf8[] = "Aé♣";
    wchar_t wide[] = L"A\101\x42";
    wchar_t wide_utf8[] = L"é";

    CHECK(sizeof(double) == 8 && sizeof(unsigned long) == 4);
    CHECK(small_signed == -123LL);
    CHECK(small_unsigned == 123ULL);
    CHECK(classification(static_nan) == 2);
    CHECK(classification(static_inf) == 1);
    CHECK(classification(static_invalid) == 2);
    CHECK(classification(static_divzero) == 1);
    CHECK(nan_equal == 0 && nan_unequal == 1);
    CHECK(nan_less == 0 && nan_greater == 0);
    CHECK(nan_lesseq == 0 && nan_greatereq == 0);
    CHECK(nan_true == 7 && nan_not == 0);
    CHECK(zero_false == 9);
    CHECK(int_size == sizeof(int) && selected == 37);
    CHECK(short_or == 1 && short_and == 0);
    d = 0.0 / 0.0; CHECK(classification(d) == 2);
    d = 1.0 / 0.0; CHECK(classification(d) == 1);
    d = -1.0 / 0.0; CHECK(classification(d) == -1);
    d = (1.0 / 0.0) - (1.0 / 0.0); CHECK(classification(d) == 2);
    d = (1.0 / 0.0) * 0.0; CHECK(classification(d) == 2);
    d = (1.0e308 * 1.0e308) * 0.0; CHECK(classification(d) == 2);
    CHECK((1.0e309 > 1.0) == 1);
    CHECK((1.0e309 == 1.0e309) == 1);
    CHECK((1.0e309 < 1.0e309) == 0);
    d = (double)1.0e39f; CHECK(classification(d) == 1);
    d = ((double)1.0e39f) * 0.0; CHECK(classification(d) == 2);
    d = 1.0e39f * 0.0; CHECK(classification(d) == 2);
    f = 0.0f / 0.0f; CHECK(classification((double)f) == 2);
    f = INFINITY; CHECK(classification((double)f) == 1);
    f = NAN; CHECK(classification((double)f) == 2);
    d = 6.0 / 3.0; CHECK(d == 2.0);

    CHECK((unsigned char)utf8[1] == 0xc3);
    CHECK((unsigned char)utf8[2] == 0xa9);
    CHECK((unsigned char)utf8[3] == 0xe2);
    CHECK((unsigned char)utf8[4] == 0x99);
    CHECK((unsigned char)utf8[5] == 0xa3);
    CHECK(utf8[6] == 0);
    CHECK(wide[0] == 'A' && wide[1] == 'A' && wide[2] == 'B' && wide[3] == 0);
    CHECK(L'A' == 'A' && L'\101' == 'A' && L'\x42' == 'B');
    CHECK((unsigned char)wide_utf8[0] == 0xc3);
    CHECK((unsigned char)wide_utf8[1] == 0xa9);
    CHECK(wide_utf8[2] == 0);
    if (failures)
        return 1;
    puts("ACK frontend regressions ok");
    return 0;
}
