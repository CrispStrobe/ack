/* Probe strdup's size_t arithmetic without making a large allocation. */
#include <stdlib.h>
#include <string.h>

static volatile size_t length = 4294967313UL;
static volatile size_t seen;

size_t strlen(const char *s)
{
    return length;
}

void *malloc(size_t size)
{
    seen = size;
    return NULL;
}

int main(void)
{
    if (strdup("test") != NULL || seen != length + 1)
        return 30;
    return 0;
}
