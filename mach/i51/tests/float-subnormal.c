/* Subnormal operands follow the same flush-to-zero contract in arithmetic
 * and all six comparisons. The bit patterns are independent boundary cases.
 * -DWRONG_EXPECTATION=1 deliberately changes the comparison oracle. */
#include "test.h"

#ifndef WRONG_EXPECTATION
#define WRONG_EXPECTATION 0
#endif

typedef union { float value; uint32_t bits; } number;
uint32_t subnormal_bits[] = { 1UL, 0x7fffffUL, 0x80000001UL, 0x807fffffUL };
float comparison_zero;

int main(void)
{
    number input, sum;
    unsigned int i;
    unsigned char relations;
    for (i = 0; i < 4; i++) {
        input.bits = subnormal_bits[i];
        sum.value = input.value + comparison_zero;
        if (sum.bits != 0) _exit(90);
        relations = (input.value < comparison_zero)
            | (input.value <= comparison_zero) << 1
            | (input.value == comparison_zero) << 2
            | (input.value != comparison_zero) << 3
            | (input.value > comparison_zero) << 4
            | (input.value >= comparison_zero) << 5;
        if (relations != (WRONG_EXPECTATION ? 0x27 : 0x26)) _exit(91);
    }
    finished();
    return 0;
}
