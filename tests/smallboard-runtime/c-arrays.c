#include <stdlib.h>

int main(void)
{
    int values[5], i, sum = 0;
    for (i = 0; i < 5; i++)
        values[i] = (i + 1) * (i + 1);
    for (i = 4; i >= 0; i--)
        sum += values[i];
    exit(sum == 55 ? 0 : 1);
}
