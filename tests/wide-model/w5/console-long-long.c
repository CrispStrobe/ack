#include <errno.h>
#include <limits.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

int main(void)
{
    char text[96], *end;
    long long n;
    unsigned long long u;
    int tail;
    const char *expected = "-9223372036854775808|18446744073709551615|0x812345672468ace0|17";

    if (sizeof(long long) != 8 || sizeof(long) != 8 || sizeof(int) != 4)
        return 1;
    if (snprintf(text, sizeof(text), "%lld|%llu|%#llx|%d", LLONG_MIN,
                 ULLONG_MAX, 0x812345672468ace0ULL, 17) != strlen(expected) ||
        strcmp(text, expected))
        return 2;
    if (sscanf(text, "%lld|%llu|%llx|%d", &n, &u, &u, &tail) != 4 ||
        n != LLONG_MIN || u != 0x812345672468ace0ULL || tail != 17)
        return 3;
    if (sscanf("18446744073709551615!", "%llu%n", &u, &tail) != 1 ||
        u != ULLONG_MAX || tail != 20)
        return 4;
    errno = 0;
    if (strtoll("-9223372036854775809!", &end, 10) != LLONG_MIN ||
        errno != ERANGE || *end != '!')
        return 5;
    errno = 0;
    if (strtoull("18446744073709551616!", &end, 10) != ULLONG_MAX ||
        errno != ERANGE || *end != '!')
        return 6;
    return 0;
}
