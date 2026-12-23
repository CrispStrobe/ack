#include "test.h"

/* The case labels of a switch that cannot be reached do not exist, but its
 * descriptor could still name them, so the program did not link. The global
 * optimiser aborted on statements before the first case. */

unsigned char table[8];
unsigned g;

int after_return(int n)
{
    return n + 1;
    switch (n)
    {
        case 1: return 5;
        case 2: return 6;
        case 3: return 9;
    }
    return 0;
}

long before_case(unsigned long p)
{
    unsigned char a = 66;
    signed char b = 90;
    unsigned c = 2;
    unsigned long d = 1;
    unsigned long e[8];

    e[0] = p;
    switch (b / 45 & 7)
    {
        if (a != p)
        {
            switch ((int)e[3] & 15)
            {
                case 6:;
                case 1:;
            }
        }
        g = (c ? e[0] : table[5] == e[d & 7]) ? a >= (long)c : 1 - g;
        case 2: return p + 1;
    }
    return 0;
}

int in_else(int n)
{
    int r = n;

    if (31)
    {
        r = r + 1;
    }
    else
    {
        g = 29;
        switch (n >> (g & 15))
        {
            case 2:
                r = 2;
                break;
            case 6:
                r = 6;
            case 5:
                switch ((-31000 + 255) & 7)
                {
                    case 6:
                        r += g;
                        break;
                    case 4:
                        r = after_return(r);
                        break;
                }
                break;
            default:
                r = 9;
        }
    }
    return r;
}

int main(void)
{
    ASSERT(in_else(7) == 8);
    ASSERT(after_return(1) == 2);
    ASSERT(before_case(41) == 42);
    finished();
}
