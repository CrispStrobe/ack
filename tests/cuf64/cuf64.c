/* Runtime check for 8-byte unsigned integer -> floating point.
 * Compares raw IEEE-754 bits through a union, avoiding libc printf/compare
 * quirks for very large doubles. */

union U { double d; unsigned long long u; };

int main(void)
{
    union U x;

    x.d = (double)0xFFFFFFFFFFFFFFFFULL;
    if (x.u != 0x43F0000000000000ULL) return 1;

    x.d = (double)0x8000000000000000ULL;
    if (x.u != 0x43E0000000000000ULL) return 2;

    x.d = (double)0x0000000100000001ULL;
    if (x.u != 0x41F0000000100000ULL) return 3;

    return 0;
}
