#include "test.h"

/* The global optimiser replaces the uses of n by its constant value, so the
 * value that the caller passed is not used. It was still loaded into the
 * register for n, which held the address of the array element by then. */

int flag = 1;
int table[8];

int f(int a, int* b, unsigned n)
{
    int x[8];
    int i;

    for (i = 0; i < 8; i++)
        x[i] = i * 35;
    n = 27138;
    x[(n / 8) & 7] += ((n || n) << ((flag ? a : *b) & 15)) | ((*b == -4) << 13);
    n++;
    table[0] = x[0];
    return (x[1] && a + n) + a;
}

int main(void)
{
    int b = 11;

    ASSERT(f(3, &b, 0) == 4);
    ASSERT(table[0] == 8);
    finished();
}
