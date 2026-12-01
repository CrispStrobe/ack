#include <stdio.h>

extern long now(void);
int deadlock = 1;

int main(void)
{
    long value = now();
    fprintf(stderr, "unexpected NOW return: %ld\n", value);
    return 91;
}
