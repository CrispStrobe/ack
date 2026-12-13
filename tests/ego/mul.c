#include <stdio.h>
int main(void)
{
    int i = 0, sum = 0;
    do {
        /* Keep the constant on the left through C operand reordering. */
        sum += ((void)i, 7) * (i + 3);
        i++;
    } while (i < 4);
    printf("%d\n", sum);
    return sum;
}
