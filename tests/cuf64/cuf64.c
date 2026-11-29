/* Runtime checks for 8-byte unsigned integer <-> floating point.
 * Compares raw IEEE-754 bits through a union, avoiding libc printf/compare
 * quirks for very large doubles. */

union U { double d; unsigned long long u; };

int main(void)
{
    union U x;
    volatile double vd;

    x.d = (double)0xFFFFFFFFFFFFFFFFULL;
    if (x.u != 0x43F0000000000000ULL) return 1;

    x.d = (double)0x8000000000000000ULL;
    if (x.u != 0x43E0000000000000ULL) return 2;

    x.d = (double)0x0000000100000001ULL;
    if (x.u != 0x41F0000000100000ULL) return 3;

    /* Floating point -> unsigned 64-bit, forced through a variable so the
     * backend helper is exercised rather than constant folding. */
    vd = 0.0;
    if ((unsigned long long)vd != 0) return 4;

    vd = 1.0;
    if ((unsigned long long)vd != 1) return 5;

    vd = 4294967296.0;
    if ((unsigned long long)vd != 0x0000000100000000ULL) return 6;

    vd = 4294967297.0;
    if ((unsigned long long)vd != 0x0000000100000001ULL) return 7;

    vd = 9223372036854775808.0;
    if ((unsigned long long)vd != 0x8000000000000000ULL) return 8;

    vd = 18446744073709549568.0;
    if ((unsigned long long)vd != 0xFFFFFFFFFFFFF800ULL) return 9;

    /* The same conversion written as a constant must not be folded with a
     * truncated 32-bit intermediate. */
    if ((unsigned long long)4294967297.0 != 0x0000000100000001ULL) return 10;

    return 0;
}
