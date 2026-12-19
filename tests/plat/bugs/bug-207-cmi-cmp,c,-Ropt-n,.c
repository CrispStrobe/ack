#include "test.h"

/*
 * With the peephole optimizer disabled, cmi/cmu are lowered directly by
 * ncg.  These comparisons used to reverse the operands.
 */

int g = 1;

int main(void)
{
    unsigned int u = 1;

    ASSERT(g < 2);
    ASSERT(g > 0);
    ASSERT(g == 1);
    ASSERT(g >= 1);
    ASSERT(g <= 1);

    ASSERT(u < 2);
    ASSERT(u > 0);
    ASSERT(u == 1);
    ASSERT(u >= 1);
    ASSERT(u <= 1);

    finished();
}
