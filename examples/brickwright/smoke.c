#include <stdio.h>

int main(void)
{
    int i;
    int sum = 0;
    for (i = 1; i <= 10; ++i)
        sum += i;
    puts(sum == 55 ? "ACK smoke ok" : "ACK smoke failed");
    return sum == 55 ? 0 : 1;
}
