#include <stdlib.h>

static int values[] = { 7, -2, 0, 7, 3, -9, 7, 21, -2, 4 };
static int expected[] = { -9, -2, -2, 0, 3, 4, 7, 7, 7, 21 };
static int nested[] = { 1, 2, 3 };
static int entered;
static volatile unsigned long high = 0x8000000000000000UL;
static volatile int shift = 33;

static int descending(const void *a, const void *b)
{
    return *(const int *)b - *(const int *)a;
}

static int ascending(const void *a, const void *b)
{
    if (!entered) {
        entered = 1;
        qsort(nested, 3, sizeof(int), descending);
    }
    return *(const int *)a - *(const int *)b;
}

int main(void)
{
    int i, key;
    int *found;
    if (high >> shift != 0x40000000UL)
        return 30;
    qsort(values, 0, sizeof(int), ascending);
    if (entered)
        return 31;
    qsort(values, 10, sizeof(int), ascending);
    if (nested[0] != 3 || nested[1] != 2 || nested[2] != 1)
        return 32;
    for (i = 0; i < 10; ++i)
        if (values[i] != expected[i])
            return 33;
    key = 4;
    found = bsearch(&key, values, 10, sizeof(int), ascending);
    if (found != &values[5])
        return 34;
    key = 8;
    if (bsearch(&key, values, 10, sizeof(int), ascending) ||
        bsearch(&key, values, 0, sizeof(int), ascending))
        return 35;
    return 0;
}
