/* Integer conversion boundaries and end pointers, separate from scanf. */
#include <errno.h>
#include <inttypes.h>
#include <limits.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static int failures;

#define CHECK(condition) do { \
    if (!(condition)) { printf("FAIL conversions line %d\n", __LINE__); failures++; } \
} while (0)

int main(void)
{
    char *end;
    const char *s;
    long long n;
    unsigned long long u;
    unsigned long ul;
    lldiv_t ld;
    imaxdiv_t md;

    errno = 0;
    s = "9223372036854775807!";
    n = strtoll(s, &end, 10);
    CHECK(n == LLONG_MAX && end == s + 19 && errno == 0);
    s = "-9223372036854775808!";
    n = strtoll(s, &end, 10);
    CHECK(n == LLONG_MIN && end == s + 20 && errno == 0);
    s = "18446744073709551615!";
    u = strtoull(s, &end, 10);
    CHECK(u == ULLONG_MAX && end == s + 20 && errno == 0);
    CHECK(strtoull("-1", (char **)0, 10) == ULLONG_MAX);
    CHECK(strtoll(" \t+127!", &end, 10) == 127 && *end == '!');
    CHECK(strtoll("zZ!", &end, 36) == 1295 && *end == '!');
    CHECK(strtoull("0XfF!", &end, 0) == 255 && *end == '!');

    /* A hexadecimal prefix is recognized only when a digit follows it. */
    s = "0x";
    n = strtoll(s, &end, 0);
    CHECK(n == 0 && end == s + 1);
    n = strtoll(s, &end, 16);
    CHECK(n == 0 && end == s + 1);
    s = "-0xG";
    n = strtoll(s, &end, 0);
    CHECK(n == 0 && end == s + 2);
    s = "0";
    n = strtoll(s, &end, 16);
    CHECK(n == 0 && end == s + 1);
    s = "08";
    n = strtoll(s, &end, 0);
    CHECK(n == 0 && end == s + 1);
    s = "  -!";
    n = strtoll(s, &end, 10);
    CHECK(n == 0 && end == s && errno == 0);
    s = "";
    u = strtoull(s, &end, 10);
    CHECK(u == 0 && end == s);

    /* Overflow does not extend the subject sequence past valid digits. */
    errno = 0;
    s = "184467440737095516160xyz";
    u = strtoull(s, &end, 10);
    CHECK(u == ULLONG_MAX && errno == ERANGE && end == s + 21);
    errno = 0;
    s = "-9223372036854775809!";
    n = strtoll(s, &end, 10);
    CHECK(n == LLONG_MIN && errno == ERANGE && end == s + 20);
    errno = 0;
    s = "9223372036854775808!";
    n = strtoll(s, &end, 10);
    CHECK(n == LLONG_MAX && errno == ERANGE && end == s + 19);
    errno = 0;
    s = "0x10000000000000000g";
    u = strtoull(s, &end, 0);
    CHECK(u == ULLONG_MAX && errno == ERANGE && *end == 'g');

    /* The original long parser supplies the narrow intmax_t platforms. */
    errno = 0;
    s = "0xG";
    CHECK(strtol(s, &end, 0) == 0 && end == s + 1);
    s = sizeof(long) == 8 ? "18446744073709551616abc" : "4294967296abc";
    ul = strtoul(s, &end, 10);
    CHECK(ul == ULONG_MAX && errno == ERANGE && *end == 'a');

    /* Invalid bases are rejected consistently without consuming input. */
    s = "123";
    errno = 0;
    CHECK(strtoll(s, &end, 1) == 0 && errno == EINVAL && end == s);
    errno = 0;
    CHECK(strtoul(s, &end, 37) == 0 && errno == EINVAL && end == s);

    errno = 0;
    s = "184467440737095516160xyz";
    CHECK(strtoumax(s, &end, 10) == UINTMAX_MAX && errno == ERANGE && end == s + 21);
    errno = 0;
    CHECK(strtoimax("-9223372036854775808", (char **)0, 10) == INTMAX_MIN && errno == 0);
    CHECK(llabs(-LLONG_MAX) == LLONG_MAX);
    CHECK(imaxabs(-1234567890123LL) == 1234567890123LL);
    ld = lldiv(-7, 2);
    CHECK(ld.quot == -3 && ld.rem == -1);
    ld = lldiv(7, -2);
    CHECK(ld.quot == -3 && ld.rem == 1);
    ld = lldiv(-7, -2);
    CHECK(ld.quot == 3 && ld.rem == -1);
    ld = lldiv(4294967297LL, -2);
    CHECK(ld.quot == -2147483648LL && ld.rem == 1);
    md = imaxdiv(-7, 2);
    CHECK(md.quot == -3 && md.rem == -1);
    md = imaxdiv(7, -2);
    CHECK(md.quot == -3 && md.rem == 1);
    md = imaxdiv(-7, -2);
    CHECK(md.quot == 3 && md.rem == -1);

    return failures ? 1 : 0;
}
