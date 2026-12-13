#include <stdio.h>

/* Inlining identity first saves enough space for the outer call in the
 * loop. Inlining inner inside that expansion exercises mod_actuals. */
static int identity(int x)
{
    return x;
}

static int inner(int x)
{
    return x + 13;
}

static int outer(int x)
{
    return inner(x);
}

int main(void)
{
    int i, sum = 0;
    for (i = 0; i < 3; i++)
        sum = identity(sum) + outer(i);
    printf("%d\n", sum);
    return sum;
}
