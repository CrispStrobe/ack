#include <stdlib.h>

static int square(int value)
{
    return value * value;
}

static void accumulate(int* sum, int value)
{
    *sum += square(value);
}

int main(void)
{
    int i, sum = 0, product = 1;
    for (i = 1; i <= 6; i++)
    {
        accumulate(&sum, i);
        product *= i;
    }
    exit(sum == 91 && product == 720 ? 0 : 1);
}
