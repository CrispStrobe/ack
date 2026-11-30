/* Regression for MIPS frames larger than the signed 16-bit displacement. */

#include <stdio.h>

int main(void)
{
    char a[100000];
    int i;

    for (i = 0; i < 100000; i++)
        a[i] = (char)(i & 0x7f);
    a[0] = 'A';
    a[99999] = 'Z';

    printf("%c%c %d\n", a[0], a[99999], a[54321]);
    return 0;
}
