#include <limits.h>
#include "test.h"

/* Dividing the most negative value by one is defined in C, but an 8086 idiv
 * whose quotient is the most negative value raises a divide error. Globals
 * defeat constant folding. */
int imin = INT_MIN;
int ione = 1;
long lmin = LONG_MIN;
long lone = 1;

/* Bypasses the CRT, so there's no stdio. */
void _m_a_i_n(void)
{
    ASSERT((imin / ione) == INT_MIN);
    ASSERT((imin % ione) == 0);
    ASSERT((imin / 1) == INT_MIN);
    ASSERT((imin % 1) == 0);
    ASSERT((lmin / lone) == LONG_MIN);
    ASSERT((lmin % lone) == 0);

    finished();
}
