/* The C half of mixed22.e and mixed44.e: EM calls C, and C calls back into EM. */
#include <stdio.h>

int from_em(int value);

void c_puts(const char *text)
{
    printf("%s from C\n", text);
}

int twice(int value)
{
    return from_em(value) * 2;
}
