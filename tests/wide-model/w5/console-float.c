#include <errno.h>
#include <float.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static double add(double a, double b) { return a + b; }
static float arithmetic(float a, float b) { return -(a + b) * (a - b) / b; }

int main(int argc, char** argv)
{
    char out[32], *end;
    float f;
    double d;
    long double ld;
    int n, tail;
    volatile float a = 3.5f, b = 0.5f;
    volatile unsigned long u = 4294967297UL;
    volatile double minus = -17.75;

    if (argc > 1) {
        if (scanf("%lf", &d) != 1 || d != 2.75 || getchar() != '!')
            return 9;
        if (printf("%+.2f", d) != 5 || fprintf(stderr, "%.1e", d) != 7)
            return 10;
        return 0;
    }

    if (arithmetic(a, b) != -24.0f || (unsigned long)(double)u != u ||
        (long)minus != -17 || add((double)a, b) != 4.0 || minus >= -17.0)
        return 1;
    n = snprintf(out, sizeof(out), "%+.2f|%.1E|%#.3Lg|%d", -1.25, 125.0,
                 2.5L, 17);
    if (n != 21 || strcmp(out, "-1.25|1.2E+02|2.50|17"))
        return 2;
    if (snprintf(out, 5, "%.4f", 1.5) != 6 || strcmp(out, "1.50"))
        return 3;
    if (sscanf("-.5 1.25e2 +7.5!", "%f %lf %Lf%n%c", &f, &d, &ld, &n, out) != 4 ||
        f != -0.5f || d != 125.0 || ld != 7.5L || n != 15 || out[0] != '!')
        return 4;
    if (sscanf("3.25X7", "%4lf%c%d", &d, out, &tail) != 3 ||
        d != 3.25 || out[0] != 'X' || tail != 7)
        return 5;
    if (sscanf("1e+!", "%lf", &d) != 0)
        return 6;
    errno = 0;
    d = strtod("1e999!", &end);
    if (d <= 0 || errno != ERANGE || *end != '!')
        return 7;
    if (snprintf(out, sizeof(out), "%g|%.1f", d, -0.0) != 8 || strcmp(out, "inf|-0.0"))
        return 8;
    errno = 0;
    d = strtod("NaN?", &end);
    if (*end != '?' || errno || snprintf(out, sizeof(out), "%G", d) != 3 || strcmp(out, "NAN"))
        return 11;
    if (snprintf(out, sizeof(out), "%.128f", DBL_MAX) != 438 || strlen(out) != sizeof(out) - 1)
        return 12;
    return 0;
}
