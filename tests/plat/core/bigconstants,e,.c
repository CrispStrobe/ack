#include "test.h"

/* Operations of a register variable with a constant that needs more than one
 * instruction to load. ARM assembled the first of those wrongly. */

long l = 0x12345678L;

/* Bypasses the CRT, so there's no stdio. */
void _m_a_i_n(void)
{
    register long a = l;
    register long b = l;
    register long c = l;

    a ^= 0xbd8eL;
    b &= 0x5a5aL;
    c |= 0x10009L;
    ASSERT(a == 0x1234ebf6L);
    ASSERT(b == 0x5258L);
    ASSERT(c == 0x12355679L);
    a -= 0x1234L;
    ASSERT(a == 0x1234d9c2L);
    ASSERT(a > 0x1234d9c1L);
    ASSERT(!(a > 0x1234d9c3L));
    finished();
}
