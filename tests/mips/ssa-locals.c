#include <stdio.h>
#include <stdlib.h>

void candidate(unsigned *, int, unsigned);
void memory_reference(unsigned *, int, unsigned);
struct test_case {
    unsigned seed;
    int branch;
    unsigned expected[8];
};
#include "ssa-cases.h"

static unsigned output[10];

static int check(void (*function)(unsigned *, int, unsigned), struct test_case *c)
{
    int i;
    for (i = 0; i < 10; ++i) output[i] = 0xcafef00dU;
    function(output + 1, c->branch, c->seed);
    if (output[0] != 0xcafef00dU || output[WORDS + 1] != 0xcafef00dU)
        return 0;
    for (i = 0; i < WORDS; ++i)
        if (output[i + 1] != c->expected[i]) return 0;
    return 1;
}

int main(void)
{
    int i;
    for (i = 0; i < sizeof(cases) / sizeof(cases[0]); ++i)
        if (!check(candidate, &cases[i]) || !check(memory_reference, &cases[i])) {
            puts("MIPS local promotion: failed");
            return 1;
        }
    puts("MIPS local promotion: passed");
    return 0;
}
