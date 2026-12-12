#include <stdlib.h>
#include <stdint.h>

int main(void)
{
    unsigned char *a, *b, *c;
    void *(*allocate)(size_t) = malloc;
    volatile size_t huge = SIZE_MAX;
    a = allocate(8);
    b = calloc(4, 3);
    if (!a || !b || a == b || b[0] || b[11])
        return 20;
    a[0] = 0x80;
    a[7] = 0xff;
    c = realloc(a, 64);
    if (!c || c[0] != 0x80 || c[7] != 0xff)
        return 21;
    if (calloc(huge, 2) || realloc(c, huge))
        return 22;
    if (c[0] != 0x80 || c[7] != 0xff)
        return 23;
    free(c);
    free(b);
    free(NULL);
    return 0;
}
