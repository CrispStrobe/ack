#include <stdio.h>
#include <stdlib.h>

extern unsigned char *default_address(void), *optional_address(void);
extern unsigned char *zero_address(void), *byte_address(void), *half_address(void);
extern unsigned char *word_address(void), *wide_address(void), *float_address(void);
extern unsigned char *double_address(void), *pointer_address(void), *numeric_address(void);
extern unsigned char *procedure_address(void), *label_address(void), *numeric_target(void);
extern void *label_target(void);
extern int sentinel(void), anchor[2];
extern void optional_accesses(unsigned *);
extern void fragment_values(unsigned *);
#include "hol-cases.h"

#ifndef WRONG_EXPECTATION
#define WRONG_EXPECTATION 0
#endif

int main(void)
{
    unsigned char *regions[12];
    unsigned observed[6];
    unsigned fragments[10];
    static unsigned expected_fragments[10] = { 17, 23, 19, 29, 0, 0, 31, 37, 41, 43 };
    int i, j;
    fragment_values(fragments);
    if (WRONG_EXPECTATION == 3) expected_fragments[9] = 44;
    for (i = 0; i < 10; ++i)
        if (fragments[i] != expected_fragments[i]) goto failed;
    regions[0] = optional_address();
    regions[1] = zero_address();
    regions[2] = byte_address();
    regions[3] = half_address();
    regions[4] = word_address();
    regions[5] = wide_address();
    regions[6] = float_address();
    regions[7] = double_address();
    regions[8] = pointer_address();
    regions[9] = numeric_address();
    regions[10] = procedure_address();
    regions[11] = label_address();
    for (i = 0; i < 12; ++i)
        if (default_address() == regions[i]) goto failed;
    if ((regions[0] == regions[1]) != (WRONG_EXPECTATION == 2)) goto failed;
    for (i = 1; i < 8; ++i)
        for (j = 0; j < 64; ++j) {
            unsigned char expected = initial_bytes[i - 1][j];
            if (WRONG_EXPECTATION == 1 && i == 2 && j == 63) expected ^= 1;
            if (regions[i][j] != expected) goto failed;
        }
    for (j = 0; j < 16; ++j) {
        if (((void **)regions[8])[j] != (void *)(anchor + 1)) goto failed;
        if (((void **)regions[9])[j] != (void *)numeric_target()) goto failed;
        if (((int (**)(void))regions[10])[j] != sentinel) goto failed;
        if (((void **)regions[11])[j] != label_target()) goto failed;
    }
    if (((int (**)(void))regions[10])[15]() != 7) goto failed;
    optional_accesses(observed);
    if (observed[0] != 0x12345678U || observed[1] != 0x12345679U ||
        observed[2] != 0 || observed[3] != 0x12345678U || observed[4] != 0 ||
        (void *)observed[5] != (void *)regions[0]) goto failed;

    /* Write all allocations before reading any back. This checks full size,
     * distinct HOL scopes, and writable required-initialization storage. */
    for (i = 0; i < 12; ++i)
        for (j = 0; j < 64; ++j)
            regions[i][j] = (unsigned char)((i * 37 + j * 11) & 255);
    for (i = 0; i < 12; ++i)
        for (j = 0; j < 64; ++j)
            if (regions[i][j] != ((i * 37 + j * 11) & 255)) goto failed;
    puts("MIPS HOL scopes and patterns: passed");
    return 0;
failed:
    puts("MIPS HOL scopes and patterns: failed");
    return 1;
}
