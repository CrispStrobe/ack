#include <stdio.h>
#include <stdlib.h>

extern unsigned char optional_word[64], optional_byte[64], optional_double[64];
extern unsigned char optional_pointer[64], optional_large[2284], required_zero[64];
static unsigned char *regions[] = { optional_word, optional_byte, optional_double,
    optional_pointer, optional_large, required_zero };
static int lengths[] = { 64, 64, 64, 64, 2284, 64 };

#ifndef WRONG_EXPECTATION
#define WRONG_EXPECTATION 0
#endif
#ifndef REQUIRED_NONZERO
#define REQUIRED_NONZERO 0
#endif

int main(void)
{
    int i, j;
    for (j = 0; j < 64; ++j)
        if (required_zero[j] != 0) goto failed;
    if (REQUIRED_NONZERO)
        for (j = 0; j < 16; ++j)
            if (((unsigned *)optional_word)[j] != 0x80000000U) goto failed;
    /* Optional patterns do not promise an initial value.  Write every byte
     * first, then verify every region after all writes to catch overlap or
     * an initializer that reserved fewer than the requested bytes. */
    for (i = 0; i < 6; ++i)
        for (j = 0; j < lengths[i]; ++j)
            regions[i][j] = (unsigned char)((i * 37 + j * 11) & 255);
    for (i = 0; i < 6; ++i)
        for (j = 0; j < lengths[i]; ++j) {
            int expected = (i * 37 + j * 11) & 255;
            if (WRONG_EXPECTATION && i == 0 && j == 0) expected ^= 1;
            if (regions[i][j] != expected) goto failed;
        }
    puts("MIPS BSS patterns: passed");
    return 0;
failed:
    puts("MIPS BSS patterns: failed");
    return 1;
}
