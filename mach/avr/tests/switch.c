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

int main(void)
{
    volatile int offset = 0;
    int sum = 0;
    int i;

    for (i = -1; i < 5; i++)
        sum += dense(i + offset);       /* 28 */
    if (sparse(offset - 300) != 2 || sparse(offset + 1000) != 6)
        return 1;
    sum += sparse(offset + 9) + sparse(offset + 10); /* 14 */
    return sum;
}
