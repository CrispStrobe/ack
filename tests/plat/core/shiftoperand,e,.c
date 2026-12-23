#include "test.h"

/* Adding or subtracting a value shifted by a variable amount. ARM has one
 * instruction for this, which was written in a form that did not assemble. */

long seven = 7;
int two = 2;

long add(long a, long b, int n)
{
    register long r = a + (b << n);
    return r;
}

long sub(long a, long b, int n)
{
    register long r = a - (b << n);
    return r;
}

long sub_constant(long a)
{
    register long r = a;
    register long i;

    for (i = 0; i < 2; i++)
        r = r - (-28150L << (two & 15));
    return r;
}

/* Bypasses the CRT, so there's no stdio. */
void _m_a_i_n(void)
{
    ASSERT(add(100L, seven, two) == 128L);
    ASSERT(sub(100L, seven, two) == 72L);
    ASSERT(sub(100L, -seven, two & 15) == 128L);
    ASSERT(sub_constant(100L) == 225300L);
    finished();
}
