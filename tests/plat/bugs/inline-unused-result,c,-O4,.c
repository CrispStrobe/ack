#include "test.h"

/* The global optimiser puts copy() in line. The result that the caller does
 * not use stayed on the stack, so each round of the loop took more of it, and
 * the caller's registers were restored from the wrong place. */

static char text[8];

static char* copy(char* to, const char* from)
{
    char* start = to;

    while ((*to++ = *from++) != 0)
        ;
    return start;
}

int fill(int rounds)
{
    int i;
    int n = 0;

    for (i = 0; i < rounds; i++)
    {
        copy(text, "abc");
        n += text[2];
    }
    return n;
}

int main(void)
{
    int i;
    int calls = 0;

    for (i = 0; i < 3; i++)
    {
        ASSERT(fill(20) == 20 * 'c');
        calls++;
        ASSERT(calls == i + 1);
    }
    ASSERT(calls == 3);
    finished();
}
