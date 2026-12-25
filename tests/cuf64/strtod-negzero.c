/* Preserve IEEE 754 negative zero in strtod() and sscanf(), without
 * leaking a leading minus sign when no digits are matched.
 */
#include <errno.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static int is_neg_zero(double value)
{
    double pz = 0.0;
    double nz = -0.0;

    return value == 0.0
        && memcmp(&value, &nz, sizeof(double)) == 0
        && memcmp(&value, &pz, sizeof(double)) != 0;
}

static int is_pos_zero(double value)
{
    double pz = 0.0;
    double nz = -0.0;

    return value == 0.0
        && memcmp(&value, &pz, sizeof(double)) == 0
        && memcmp(&value, &nz, sizeof(double)) != 0;
}

int main(void)
{
    char* end;
    double value;
    int scanned;

    errno = 0;
    value = strtod("-0.0!", &end);
    if (!is_neg_zero(value) || errno != 0 || strcmp(end, "!") != 0)
        return 1;

    errno = 0;
    value = strtod("  -0!", &end);
    if (!is_neg_zero(value) || errno != 0 || strcmp(end, "!") != 0)
        return 2;

    errno = 0;
    value = strtod("-0.0e99999!", &end);
    if (!is_neg_zero(value) || errno != 0 || strcmp(end, "!") != 0)
        return 3;

    errno = 0;
    value = strtod("+0.0!", &end);
    if (!is_pos_zero(value) || errno != 0 || strcmp(end, "!") != 0)
        return 4;

    errno = 0;
    value = strtod("-abc", &end);
    if (!is_pos_zero(value) || errno != 0 || strcmp(end, "-abc") != 0)
        return 5;

    errno = 0;
    value = strtod("-1e-99999!", &end);
    if (!is_neg_zero(value) || errno != ERANGE || strcmp(end, "!") != 0)
        return 6;

    value = 1.0;
    scanned = sscanf("-0.0", "%lf", &value);
    if (scanned != 1 || !is_neg_zero(value))
        return 7;

    value = -1.0;
    scanned = sscanf("0.0", "%lf", &value);
    if (scanned != 1 || !is_pos_zero(value))
        return 8;

    return 0;
}
