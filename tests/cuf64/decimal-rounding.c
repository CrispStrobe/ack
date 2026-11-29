/* Known limitation, deliberately separate from the passing runtime suite.
 * 2^64 + 2049 is one above the midpoint between adjacent binary64 values.
 * Correct rounding is therefore the upper value, 2^64 + 4096.
 * Exit 1 reproduces the remaining decimal-parser rounding defect.
 */
union U { double d; unsigned long long u; };

int main(void)
{
    union U x;

    x.d = 18446744073709553665.0;
    return x.u == 0x43F0000000000001ULL ? 0 : 1;
}
