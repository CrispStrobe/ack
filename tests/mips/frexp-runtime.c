#include <math.h>
#include <stdlib.h>
#include <unistd.h>

#ifndef WRONG_EXPECTATION
#define WRONG_EXPECTATION 0
#endif

/* Independent IEEE words: normal inputs preserve all fraction bits and
 * replace their exponent with 1022; the returned exponent restores scale. */
static struct test {
    unsigned int low, high, fraction_low, fraction_high;
    int exponent;
} cases[] = {
    {0, 0x40544000U, 0, 0x3fe44000U, 7},                 /* 81 */
    {0x9abcdef0U, 0x40523456U, 0x9abcdef0U, 0x3fe23456U, 7},
    {0, 0xc00a0000U, 0, 0xbfea0000U, 2},                 /* -3.25 */
    {0xffffffffU, 0x7fefffffU, 0xffffffffU, 0x3fefffffU, 1024},
    {0, 0x00100000U, 0, 0x3fe00000U, -1021},            /* DBL_MIN */
    {0, 0, 0, 0, 0}
};
static volatile unsigned int mask_source = 0x89abcdefU;

int main(void)
{
    union { double value; unsigned int words[2]; } source, fraction, result;
    unsigned int i, repeat;
    int exponent;
    char* end;
    /* ANDI zero-extends its 16-bit immediate. Negative 32-bit masks must
     * use a register operand, preserving the high half of the source. */
    if ((mask_source & 0xfffffffeU) != 0x89abcdeeU
        || (mask_source & 0xffff8000U) != 0x89ab8000U)
        return 7;
    for (repeat = 0; repeat < 3; repeat++)
    {
        for (i = 0; i < sizeof(cases) / sizeof(cases[0]); i++)
        {
            source.words[0] = cases[i].low;
            source.words[1] = cases[i].high;
            fraction.value = frexp(source.value, &exponent);
            if (fraction.words[0] != (cases[i].fraction_low ^ WRONG_EXPECTATION)
                || fraction.words[1] != cases[i].fraction_high
                || exponent != cases[i].exponent)
                return 1;
            result.value = ldexp(fraction.value, exponent);
            if (result.words[0] != source.words[0] || result.words[1] != source.words[1])
                return 2;
        }
    }
    result.value = sqrt(81.0);
    if (result.words[0] != 0 || result.words[1] != 0x40220000U)
        return 3;
    result.value = sqrt(2.0);
    if (result.words[0] != 0x667f3bcdU || result.words[1] != 0x3ff6a09eU)
        return 4;
    result.value = atof("21");
    if (result.words[0] != 0 || result.words[1] != 0x40350000U)
        return 5;
    result.value = strtod("-3.75x", &end);
    if (result.words[0] != 0 || result.words[1] != 0xc00e0000U || *end != 'x')
        return 6;
    write(1, "MIPS frexp runtime: passed\n", sizeof("MIPS frexp runtime: passed\n") - 1);
    return 0;
}
