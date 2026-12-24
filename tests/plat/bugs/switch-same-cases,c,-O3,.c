#include "test.h"

/* One way to the last line falls through, and the other ends in a switch where
 * all cases do the same: ego stopped with an assertion. */

int global;

int same_cases(int a)
{
    if (a)
    {
        global = a + 1;
        switch (global)
        {
            case 7: ;
            case 900: ;
            case 5000: ;
        }
    }
    else
        global = 9;
    return global + a;
}

int main(void)
{
    ASSERT(same_cases(1) == 3);
    ASSERT(same_cases(6) == 13);
    ASSERT(same_cases(0) == 9);
    finished();
}
