/* Regression for MIPS frames larger than the signed 16-bit displacement. */

#include <stdio.h>

int main(void)
{
    char a[40000];
    int i;

    for (i = 0; i < 40000; i++)
        a[i] = (char)(i & 0x7f);
    a[0] = 'A';
    a[39999] = 'Z';

    printf("%c%c %d\n", a[0], a[39999], a[24321]);
    return 0;
}
