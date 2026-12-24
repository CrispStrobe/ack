#include "test.h"

/* The assignment of zero is useless, so the global optimiser removes it. It
 * also removed the unused value in front of it, but not the instruction that
 * takes this value from the stack. So the stack pointer moved into the
 * variables of the function, and the calls overwrote them. */

struct s
{
    int a;
    unsigned e;
};

unsigned set(struct s* p)
{
    p->a = 5;
    p->e = 7;
    return 3;
}

unsigned f(int n)
{
    unsigned v = 18;
    unsigned sum = 0;
    struct s s;
    int saved[4];
    int i;

    for (i = 0; i < 4; i++)
        saved[i] = n + i;
    s.e = 1;
    for (i = 0; i < 20; i++)
    {
        v = -(0 & (s.e >> 3));
        v = set(&s);
        sum += v;
    }
    for (i = 0; i < 4; i++)
        sum += saved[i];
    return sum + s.a + s.e;
}

int main(void)
{
    ASSERT(f(10) == 118);
    ASSERT(f(20) == 158);
    finished();
}
