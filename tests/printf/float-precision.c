/* Exercise exact rounding, long precision, and padding around an exponent. */
#include <limits.h>
#include <math.h>
#include <stdio.h>
#include <string.h>

static int zeros(const char* first, const char* end)
{
    while (first < end)
        if (*first++ != '0') return 0;
    return 1;
}

int main(void)
{
    static char out[1100];
    const char* oversized = "%.999999999999999999f";
    int count, written;
    volatile double half = 2.5;
    volatile double tenth = 0.1;
    volatile double tiny = 4.9406564584124654e-324;

    written = snprintf(out, sizeof out, "%.150f%n", 0.125, &count);
    if (written != 152 || count != written || strlen(out) != 152 ||
        strncmp(out, "0.125", 5) != 0 || !zeros(out + 5, out + 152)) return 1;
    written = snprintf(out, sizeof out, "%+0160.150E!", 1.25);
    if (written != 161 || strlen(out) != 161 || strncmp(out, "+0001.25", 8) != 0 ||
        !zeros(out + 8, out + 156) || strcmp(out + 156, "E+00!") != 0) return 2;
    written = snprintf(out, sizeof out, "%#.150g", 1.25);
    if (written != 151 || strlen(out) != 151 || strncmp(out, "1.25", 4) != 0 ||
        !zeros(out + 4, out + 151)) return 3;
    if (snprintf(out, 6, "%.1000f", 0.125) != 1002 || strcmp(out, "0.125") != 0) return 4;
    if (snprintf(NULL, 0, "%.1000e", 1.25) != 1006) return 5;

    sprintf(out, "%.0f %.0f %.0f %.1f", half, 3.5, -half, 0.125);
    if (strcmp(out, "2 4 -2 0.1") != 0) return 6;
    sprintf(out, "%.1e %.2g %#.3g %#.1g", 9.96875, 99.875, 0.0, 0.0);
    if (strcmp(out, "1.0e+01 1e+02 0.00 0.") != 0) return 7;
    sprintf(out, "%.2g %.2g %.3G %.0g", 0.0000999, 0.00000999, 1234000.0, 12.0);
    if (strcmp(out, "0.0001 1e-05 1.23E+06 1e+01") != 0) return 8;
    sprintf(out, "%-10.2f|%010.2f|%.1f", -1.25, -1.25, -0.0);
    if (strcmp(out, "-1.25     |-000001.25|-0.0") != 0) return 9;
    sprintf(out, "%+010.4E", INFINITY);
    if (strcmp(out, "      +INF") != 0) return 10;

#if _EM_DSIZE == 8
    sprintf(out, "%.22f", tenth);
    if (strcmp(out, "0.1000000000000000055511") != 0) return 11;
    sprintf(out, "%.17g", tiny);
    if (strcmp(out, "4.9406564584124654e-324") != 0) return 12;
    written = snprintf(out, sizeof out, "%.1074f", tiny);
    if (written != 1076 || strlen(out) != 1076 || out[0] != '0' || out[1] != '.' ||
        !zeros(out + 2, out + 325) || strncmp(out + 325, "49406564584124654", 17) != 0 ||
        strcmp(out + 1066, "3447265625") != 0) return 13;
#endif

    if (snprintf(out, sizeof out, "%.*f", INT_MAX, 1.25) >= 0) return 14;
    if (snprintf(out, sizeof out, "%.*e", INT_MAX, 1.25) >= 0) return 15;
    if (snprintf(out, sizeof out, "%#.*g", INT_MAX, 0.0125) >= 0) return 16;
    if (snprintf(out, sizeof out, oversized, 0.0) >= 0) return 17;
    if (snprintf(NULL, 0, "x%.*f", INT_MAX - 2, 0.0) >= 0) return 18;
    if (snprintf(out, sizeof out, "%.*g", INT_MAX, 0.125) != 5 ||
        strcmp(out, "0.125") != 0) return 19;
    sprintf(out, "%.2F|%F|%F", 1.25, INFINITY, -INFINITY);
    if (strcmp(out, "1.25|INF|-INF") != 0) return 20;
    {
        volatile double nanv = NAN;
        double scanned = 0.0;
        if (nanv != nanv) {
            sprintf(out, "%F", nanv);
            if (strcmp(out, "NAN") != 0) return 21;
        }
        if (sscanf("-12.5", "%lF", &scanned) != 1 || scanned != -12.5) return 22;
    }
    return 0;
}
