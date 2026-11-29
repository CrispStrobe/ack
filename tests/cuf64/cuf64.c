/* Runtime checks for 8-byte unsigned integer <-> floating point.
 * Compares raw IEEE-754 bits through a union, avoiding libc printf/compare
 * quirks for very large doubles. */

union U { double d; unsigned long long u; };
union F { float f; unsigned int u; };

int main(void)
{
    union U x;
    union F f;
    volatile double vd;
    volatile unsigned long long vu;
    volatile float vf;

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

    /* A decimal literal at the 64-bit boundary must not wrap to zero. */
    x.d = 18446744073709551616.0;
    if (x.u != 0x43F0000000000000ULL) return 11;

    /* 32-bit unsigned conversion must not saturate at INT32_MAX. */
    vd = 3000000000.0;
    if ((unsigned long)vd != 3000000000UL) return 12;

    vf = 3000000000.0f;
    if ((unsigned long)vf != 3000000000UL) return 13;

    /* Exponent 52 needs no mantissa shift. The old i386 helper underflowed
     * its loop counter here and performed 2^32 shifts. Keep a process
     * timeout on this test as well as checking the numeric result. */
    vd = 4503599627370496.0;
    if ((unsigned long long)vd != 0x0010000000000000ULL) return 14;
    vd = 4503599627370497.0;
    if ((unsigned long long)vd != 0x0010000000000001ULL) return 15;
    vd = 9007199254740991.0;
    if ((unsigned long long)vd != 0x001FFFFFFFFFFFFFULL) return 16;

    /* Force unsigned integer -> float/double through runtime helpers.
     * The float result must consume all eight input bytes on both ABIs. */
    vu = 0xFFFFFFFFFFFFFFFFULL;
    x.d = (double)vu;
    if (x.u != 0x43F0000000000000ULL) return 17;
    f.f = (float)vu;
    if (f.u != 0x5F800000UL) return 18;
    vu = 1;
    f.f = (float)vu;
    if (f.u != 0x3F800000UL) return 19;
    vu = 0x0000000100000001ULL;
    f.f = (float)vu;
    if (f.u != 0x4F800000UL) return 20;

    /* Single -> unsigned 64-bit must widen the source, not use the
     * generic 32-bit integer-result helper. */
    vf = 1.75f;
    if ((unsigned long long)vf != 1) return 21;
    vf = 4294967296.0f;
    if ((unsigned long long)vf != 0x0000000100000000ULL) return 22;
    vf = 9223372036854775808.0f;
    if ((unsigned long long)vf != 0x8000000000000000ULL) return 23;
    vd = 0.75;
    if ((unsigned long long)vd != 0) return 24;
    vd = -0.75;
    if ((unsigned long long)vd != 0) return 25;

    return 0;
}
