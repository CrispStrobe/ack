/* Check the printf long long length modifier without depending on the
 * host shell or locale. */

#include <stdio.h>
#include <string.h>

int main(void)
{
    char buf[64];
    long long count = -1;

    sprintf(buf, "%llu", 18446744073709551615ULL);
    if (strcmp(buf, "18446744073709551615") != 0) return 1;

    sprintf(buf, "%lld", -1234567890123LL);
    if (strcmp(buf, "-1234567890123") != 0) return 2;

    sprintf(buf, "%llx", 0x123456789abcdef0ULL);
    if (strcmp(buf, "123456789abcdef0") != 0) return 3;

    sprintf(buf, "%020llu", 1234567890123456789ULL);
    if (strcmp(buf, "01234567890123456789") != 0) return 4;

    /* Large double formatting goes through _dbl_ext_cvt. */
    sprintf(buf, "%.0f", 18446744073709551616.0);
    if (strcmp(buf, "18446744073709551616") != 0) return 5;

    sprintf(buf, "%lld", (-9223372036854775807LL - 1));
    if (strcmp(buf, "-9223372036854775808") != 0) return 6;

    sprintf(buf, "1234567%lln", &count);
    if (count != 7) return 7;

    /* Alternate octal changes precision; it must not duplicate a zero
     * already present in the value or requested precision. */
    sprintf(buf, "%#llo", 0ULL);
    if (strcmp(buf, "0") != 0) return 8;
    sprintf(buf, "%#.3llo", 1ULL);
    if (strcmp(buf, "001") != 0) return 9;
    sprintf(buf, "%#.0llo", 0ULL);
    if (strcmp(buf, "0") != 0) return 10;
    sprintf(buf, "%#llo", 8ULL);
    if (strcmp(buf, "010") != 0) return 11;

    /* Zero has no hexadecimal prefix, even with '#'. Padding must not
     * copy a nonexistent prefix or stale bytes from the render buffer. */
    sprintf(buf, "%#llx", 0xABCDEULL);
    if (sprintf(buf, "[%#06llx]", 0ULL) != 8) return 12;
    if (strcmp(buf, "[000000]") != 0) return 13;
    sprintf(buf, "%#08llX", 0ULL);
    if (strcmp(buf, "00000000") != 0) return 14;
    sprintf(buf, "%#08llX", 0xABCDULL);
    if (strcmp(buf, "0X00ABCD") != 0) return 15;
    sprintf(buf, "%+.5lld", 42LL);
    if (strcmp(buf, "+00042") != 0) return 16;
    sprintf(buf, "%.0llu", 0ULL);
    if (strcmp(buf, "") != 0) return 17;

    /* The shared formatting rules must also hold for the old widths. */
    sprintf(buf, "%#o/%#.3lo/%#06x", 0U, 1UL, 0U);
    if (strcmp(buf, "0/001/000000") != 0) return 18;

    /* Integer precision shares the outer field layout with floating output. */
    sprintf(buf, "%+010.2f", 1.25);
    if (strcmp(buf, "+000001.25") != 0) return 19;
    sprintf(buf, "% 010.2f", 1.25);
    if (strcmp(buf, " 000001.25") != 0) return 20;
    sprintf(buf, "%-10.2f", -1.25);
    if (strcmp(buf, "-1.25     ") != 0) return 21;

    return 0;
}
