/* Check inttypes.h format macros, 64-bit conversions and imax functions. */

#include <inttypes.h>
#include <stdio.h>
#include <string.h>

int main(void)
{
    char b[128];
    int64_t s = -1234567890123LL;
    uint64_t u = 18446744073709551615ULL;
    intmax_t m;
    uintmax_t um;
    imaxdiv_t d;
    long long v;
    unsigned long long uv;

    sprintf(b, "%" PRId64, s);
    if (strcmp(b, "-1234567890123") != 0) return 1;
    sprintf(b, "%" PRIu64, u);
    if (strcmp(b, "18446744073709551615") != 0) return 2;
    sprintf(b, "%" PRIx64, (uint64_t)0x123456789abcdef0ULL);
    if (strcmp(b, "123456789abcdef0") != 0) return 3;

    if (sscanf("-9223372036854775807", "%" SCNd64, &v) != 1) return 4;
    if (v != -9223372036854775807LL) return 5;
    if (sscanf("18446744073709551615", "%" SCNu64, &uv) != 1) return 6;
    if (uv != 18446744073709551615ULL) return 7;

    m = strtoimax("-1234567890123", (char **)0, 10);
    if (m != -1234567890123LL) return 8;
    um = strtoumax("18446744073709551615", (char **)0, 10);
    if (um != 18446744073709551615ULL) return 9;

    d = imaxdiv(7, -2);
    if (d.quot != -3 || d.rem != 1) return 10;
    if (imaxabs(-1234567890123LL) != 1234567890123LL) return 11;

    return 0;
}
