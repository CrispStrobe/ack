/* Both switches become compares, so their descriptors must not be emitted:
 * run.sh checks that this module has no initialized data. */

static int dense(int value)
{
    switch (value)
    {
        case 0: return 3;
        case 1: return 5;
        case 2: return 7;
        case 3: return 11;
    }
    return 1;
}

static int sparse(int value)
{
    switch (value)
    {
        case -300: return 2;
        case 9: return 4;
        case 1000: return 6;
        case 20000: return 8;
        default: return 10;
    }
}

/* A long selector: the values differ only in the high word. */
static int densel(long value)
{
    switch (value)
    {
        case 65535: return 1;
        case 65536: return 2;
        case 65537: return 3;
        case 65538: return 4;
    }
    return 5;
}

static int sparsel(unsigned long value)
{
    switch (value)
    {
        case 0: return 1;
        case 0x10000: return 2;
        case 0x7fffffff: return 3;
        case 0x80000000: return 4;
        case 0xffffffff: return 5;
        default: return 6;
    }
}

static int longs(long zero)
{
    if (densel(zero + 65535) != 1 || densel(zero + 65536) != 2
        || densel(zero + 65538) != 4 || densel(zero - 1) != 5
        || densel(zero) != 5 || densel(zero + 1) != 5)
        return 0;
    return sparsel(zero) == 1 && sparsel(zero + 0x10000) == 2
        && sparsel(zero + 0x7fffffff) == 3 && sparsel(zero + 0x80000000) == 4
        && sparsel(zero - 1) == 5 && sparsel(zero + 0xffff) == 6;
}

int main(void)
{
    volatile int offset = 0;
    int sum = 0;
    int i;

    for (i = -1; i < 5; i++)
        sum += dense(i + offset);       /* 28 */
    if (sparse(offset - 300) != 2 || sparse(offset + 1000) != 6)
        return 1;
    if (!longs(offset))
        return 2;
    sum += sparse(offset + 9) + sparse(offset + 10); /* 14 */
    return sum;
}
