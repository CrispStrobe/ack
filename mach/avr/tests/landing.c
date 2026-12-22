/* Locals of all sizes that change between setjmp and longjmp, and locals that
 * do not.  Returns 42, or the number of the check that failed. */

#include <setjmp.h>

jmp_buf there;

void hop(int n)
{
    if (n)
        hop(n - 1);
    else
        longjmp(there, 5);
}

int test(int a, int b)
{
    volatile int v;
    volatile unsigned char c;
    volatile long l;
    int kept = a * 3;
    int r;

    v = 1;
    c = 2;
    l = 3;
    if ((r = setjmp(there)) == 0)
    {
        v = a + 100;
        c = a + 7;
        l = a + 100000L;
        hop(b);
    }
    return r == 5 && v == a + 100 && c == (unsigned char)(a + 7)
        && l == a + 100000L && kept == a * 3;
}

int count(void)
{
    volatile int n;
    volatile unsigned char k;
    int t;

    n = 0;
    k = 0;
    t = setjmp(there);
    n++;
    k += 3;
    if (n < 6)
        longjmp(there, n);
    return n * 100 + k + t;
}

int main(void)
{
    int i;

    for (i = 0; i < 4; i++)
        if (!test(i, i))
            return i + 1;
    return count() == 623 ? 42 : 5;
}
