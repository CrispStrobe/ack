/* Regression for PowerPC frames larger than the signed 16-bit displacement. */

#include <stdio.h>

int main(void)
{
    char a[33000];
    int i;

    for (i = 0; i < 33000; i++)
        a[i] = (char)(i & 0x7f);
    a[0] = 'A';
    a[32999] = 'Z';

    printf("%c%c %d\n", a[0], a[32999], a[24321]);
    return 0;
}
