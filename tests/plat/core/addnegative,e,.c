#include "test.h"

/* Adding a negative constant that needs more than one instruction to load:
 * ARM subtracted the operands the wrong way round. */

long g = 33;
unsigned u = 33;

long add(long x)
{
    return x + -94081L;
}

/* Bypasses the CRT, so there's no stdio. */
void _m_a_i_n(void)
{
    g += -94081L;
    ASSERT(g == -94048L);
    ASSERT(add(100000L) == 5919L);
    ASSERT(add(-1L) == -94082L);
    u += -30011;
    ASSERT(u == 33u - 30011u);
    finished();
}
