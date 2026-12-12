#include <stdio.h>

static int increase(int x)
{
    return x + 13;
}

int main(void)
{
    int i, sum = 0;
    for (i = 0; i < 3; i++)
        sum += increase(i);
    printf("%d\n", sum);
    return sum;
}
