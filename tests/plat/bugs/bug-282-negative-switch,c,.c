#include "test.h"

int test_switch(int value)
{
    switch (value)
    {
        case -1:
        case 1:
            return 1;
        default:
            return 0;
    }
}

void _m_a_i_n(void)
{
    ASSERT(test_switch(-1) == 1);
    ASSERT(test_switch(0) == 0);
    ASSERT(test_switch(1) == 1);
    ASSERT(test_switch(2) == 0);
    finished();
}
