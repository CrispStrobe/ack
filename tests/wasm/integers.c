#include <stdio.h>
#include <string.h>

static int add(int left, int right)
{
    return left + right;
}

int main(void)
{
    char name[16];
    int i;
    int sum = 0;
    long product = 1;
    unsigned int wrap = 65535U;

    strcpy(name, "CP/M");
    if (strlen(name) != 4 || strcmp(name, "CP/M") != 0)
        return 1;
    for (i = 1; i <= 6; ++i)
    {
        sum = add(sum, i);
        product *= i;
    }
    printf("%s sum=%d factorial=%ld wrap=%u\n",
        name, sum, product, wrap + 1U);
    return sum != 21 || product != 720L;
}
