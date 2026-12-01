#include <unistd.h>

extern double promote(float);
extern float narrow(double);
extern void store_promoted(double*, float);
extern void store_narrowed(float*, double);
extern float signed_float(int);
extern double signed_double(int);
extern float unsigned_float(unsigned int);
extern double unsigned_double(unsigned int);
extern int float_signed(float);
extern int double_signed(double);
extern unsigned int float_unsigned(float);
extern unsigned int double_unsigned(double);
extern float float_add(float, float);
extern float float_subtract(float, float);
extern float float_multiply(float, float);
extern float float_divide(float, float);

union single { unsigned int bits; float value; };
union real { unsigned int bits[2]; double value; };
struct promotion { unsigned int source, low, high; };
struct narrowing { unsigned int low, high, result; };
struct integer { unsigned int source, single, low, high; };
struct reverse { unsigned int low, high, result; };
struct arithmetic { unsigned int left, right, sum, difference, product, quotient; };
#include "cases.h"

#define COUNT(a) (sizeof(a) / sizeof(a[0]))
#define CHECK(condition, code) do { if (!(condition)) return code; } while (0)

int main(void)
{
    union single f, fresult, right;
    union real d, dresult;
    union { unsigned int bits; int value; } integer;
    unsigned int i;
    CHECK(sizeof(float) == 4 && sizeof(double) == 8 && sizeof(int) == 4, 100);
    for (i = 0; i < COUNT(promotions); i++)
    {
        f.bits = promotions[i].source;
        dresult.value = promote(f.value);
        CHECK(dresult.bits[0] == promotions[i].low && dresult.bits[1] == promotions[i].high, 1);
        store_promoted(&dresult.value, f.value);
        CHECK(dresult.bits[0] == promotions[i].low && dresult.bits[1] == promotions[i].high, 2);
    }
    for (i = 0; i < COUNT(narrowings); i++)
    {
        d.bits[0] = narrowings[i].low;
        d.bits[1] = narrowings[i].high;
        fresult.value = narrow(d.value);
        CHECK(fresult.bits == narrowings[i].result, 3);
        store_narrowed(&fresult.value, d.value);
        CHECK(fresult.bits == narrowings[i].result, 4);
    }
    for (i = 0; i < COUNT(signed_integers); i++)
    {
        integer.bits = signed_integers[i].source;
        fresult.value = signed_float(integer.value);
        CHECK(fresult.bits == signed_integers[i].single, 5);
        dresult.value = signed_double(integer.value);
        CHECK(dresult.bits[0] == signed_integers[i].low && dresult.bits[1] == signed_integers[i].high, 6);
    }
    for (i = 0; i < COUNT(unsigned_integers); i++)
    {
        fresult.value = unsigned_float(unsigned_integers[i].source);
        CHECK(fresult.bits == unsigned_integers[i].single, 7);
        dresult.value = unsigned_double(unsigned_integers[i].source);
        CHECK(dresult.bits[0] == unsigned_integers[i].low && dresult.bits[1] == unsigned_integers[i].high, 8);
    }
    for (i = 0; i < COUNT(float_to_signed); i++)
    {
        f.bits = float_to_signed[i].low;
        integer.value = float_signed(f.value);
        CHECK(integer.bits == float_to_signed[i].result, 9);
    }
    for (i = 0; i < COUNT(float_to_unsigned); i++)
    {
        f.bits = float_to_unsigned[i].low;
        CHECK(float_unsigned(f.value) == float_to_unsigned[i].result, 10);
    }
    for (i = 0; i < COUNT(double_to_signed); i++)
    {
        d.bits[0] = double_to_signed[i].low;
        d.bits[1] = double_to_signed[i].high;
        integer.value = double_signed(d.value);
        CHECK(integer.bits == double_to_signed[i].result, 11);
    }
    for (i = 0; i < COUNT(double_to_unsigned); i++)
    {
        d.bits[0] = double_to_unsigned[i].low;
        d.bits[1] = double_to_unsigned[i].high;
        CHECK(double_unsigned(d.value) == double_to_unsigned[i].result, 12);
    }
    for (i = 0; i < COUNT(float_arithmetic); i++)
    {
        f.bits = float_arithmetic[i].left;
        right.bits = float_arithmetic[i].right;
        fresult.value = float_add(f.value, right.value);
        CHECK(fresult.bits == float_arithmetic[i].sum, 13);
        fresult.value = float_subtract(f.value, right.value);
        CHECK(fresult.bits == float_arithmetic[i].difference, 14);
        fresult.value = float_multiply(f.value, right.value);
        CHECK(fresult.bits == float_arithmetic[i].product, 15);
        fresult.value = float_divide(f.value, right.value);
        CHECK(fresult.bits == float_arithmetic[i].quotient, 16);
    }
    write(1, "MIPS conversions: passed\n", sizeof("MIPS conversions: passed\n") - 1);
    return 0;
}
