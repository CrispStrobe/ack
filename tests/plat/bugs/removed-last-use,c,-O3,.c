#include "test.h"

/* The last assignment to v is useless, so the global optimiser removes it.
 * That was also the only use of v in its block, but the register allocator
 * was not told, and gave the register of v to p. */

struct s
{
    int a;
} gs;
int zero = 0;
signed char from[8] = { 25, -10, 64, -69, -83, 29, 9, 83 };
signed char bytes[4] = { -49, -94, -99, -24 };

static int f(void)
{
    long v = 60;
    signed char* q = 0;
    struct s* p = &gs;

    q = from + 0;
    v ^= (-(*q));
    (p->a)--;
    switch ((int)(25 * v) & 15)
    {
        case 4:;
        {
            signed char* r = bytes + 4;
            long u = 0;
            while (r > bytes)
                u = u * 3 + *--r;
            v ^= u;
        }
    }
    return !zero * *q;
}

int main(void)
{
    ASSERT(f() == 25);
    ASSERT(gs.a == -1);
    finished();
}
