/* Check the printf long long length modifier without depending on the
 * host shell or locale. */

#include <stdio.h>
#include <string.h>

int main(void)
{
    char buf[64];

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

    return 0;
}
