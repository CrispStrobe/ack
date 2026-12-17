/* Base-68000 binary64 conversion and split probe. */
#include <limits.h>
#include <math.h>
#include <unistd.h>

static volatile short signed_word = -32767 - 1;
static volatile long signed_long;
static volatile unsigned short unsigned_words[] = { 0, 0x8000, 0xffff };
static volatile unsigned long unsigned_longs[] = { 0, 0x80000000UL, 0xffffffffUL };
static volatile double fractional_word = -3.75;
static volatile double fractional_long = -65537.75;
static volatile double split_value = -0.125;
static volatile double split_zero = 0.0;

static void put_double(unsigned char *out, const double *value)
{
    const unsigned char *bytes = (const unsigned char *)value;
    unsigned short one = 1;
    int little_endian = *(const unsigned char *)&one == 1;
    int i;

    for (i = 0; i < 8; ++i)
        out[i] = bytes[little_endian ? 7 - i : i];
}

static void put_word(unsigned char *out, unsigned short value)
{
    out[0] = (unsigned char)(value >> 8);
    out[1] = (unsigned char)value;
}

int main(void)
{
    double from_word = (double)signed_word;
    double from_long;
    short to_word = (short)fractional_word;
    long to_long = (long)fractional_long;
    unsigned long long_bits = (unsigned long)to_long;
    int exponent[4] = { 0x1357, 0x2468, 0x3579, 0x468a };
    double fraction, zero_fraction;
    double from_unsigned;
    unsigned char out[90];
    int i;

    signed_long = -65537L;
    from_long = (double)signed_long;

    if (CHAR_BIT != 8 || sizeof(short) != 2 || sizeof(long) != 4 ||
        sizeof(int) != 2 || sizeof(double) != 8)
        return 98;
    fraction = frexp(split_value, &exponent[1]);
    if (exponent[0] != 0x1357 || exponent[2] != 0x3579 || exponent[3] != 0x468a)
        return 97;
    zero_fraction = frexp(split_zero, &exponent[2]);
    if (exponent[0] != 0x1357 || exponent[1] != -2 || exponent[3] != 0x468a)
        return 96;

    put_double(out, &from_word);
    put_double(out + 8, &from_long);
    put_word(out + 16, (unsigned short)to_word);
    put_word(out + 18, (unsigned short)(long_bits >> 16));
    put_word(out + 20, (unsigned short)long_bits);
    put_double(out + 22, &fraction);
    put_word(out + 30, (unsigned short)exponent[1]);
    put_double(out + 32, &zero_fraction);
    put_word(out + 40, (unsigned short)exponent[2]);
    for (i = 0; i < 3; ++i) {
        from_unsigned = (double)unsigned_words[i];
        put_double(out + 42 + i * 8, &from_unsigned);
    }
    for (i = 0; i < 3; ++i) {
        from_unsigned = (double)unsigned_longs[i];
        put_double(out + 66 + i * 8, &from_unsigned);
    }
    return write(1, out, sizeof(out)) == (int)sizeof(out) ? 0 : 99;
}
