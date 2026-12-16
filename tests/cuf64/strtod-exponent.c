/* Range, end pointer and decimal-scale cancellation in runtime conversion. */
#include <errno.h>
#include <math.h>
#include <stdlib.h>
#include <string.h>

static int check(const char* input, double expected, int error, const char* tail)
{
    char* end;
    double value;

    errno = 0;
    value = strtod(input, &end);
    return value == expected && errno == error && end == input + strlen(input) - strlen(tail);
}

int main(void)
{
    static char fraction[1010];
    static char whole[1010];

    if (!check("1e65536!", HUGE_VAL, ERANGE, "!"))
        return 1;
    if (!check("-1e999999999999999999999!", -HUGE_VAL, ERANGE, "!"))
        return 2;
    if (!check("1e-999999999999999999999!", 0.0, ERANGE, "!"))
        return 3;
    if (!check("0e999999999999999999999!", 0.0, 0, "!"))
        return 4;
    if (!check("1e00000000000000000000001!", 10.0, 0, "!"))
        return 5;
    if (!check("2.5e+!", 2.5, 0, "e+!"))
        return 6;
    if (!check("  .e3", 0.0, 0, "  .e3"))
        return 7;

    fraction[0] = '0';
    fraction[1] = '.';
    memset(fraction + 2, '0', 1000);
    strcpy(fraction + 1002, "1e1001!");
    if (!check(fraction, 1.0, 0, "!"))
        return 8;
    strcpy(fraction + 1002, "1!");
    if (!check(fraction, 0.0, ERANGE, "!"))
        return 9;

    whole[0] = '1';
    memset(whole + 1, '0', 1000);
    strcpy(whole + 1001, "e-1000!");
    if (!check(whole, 1.0, 0, "!"))
        return 10;
    strcpy(whole + 1001, "!");
    if (!check(whole, HUGE_VAL, ERANGE, "!"))
        return 11;
    return 0;
}
