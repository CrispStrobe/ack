#include <math.h>
#include <stdio.h>

int main(void)
{
    volatile double v;

    v = 2.7;
    if (trunc(v) != 2.0) return 1;
    v = -2.7;
    if (trunc(v) != -2.0) return 2;
    v = 2.5;
    if (round(v) != 3.0) return 3;
    v = -2.5;
    if (round(v) != -3.0) return 4;
    v = 8.0;
    if (log2(v) != 3.0) return 5;
    v = 27.0;
    if (cbrt(v) < 2.999999 || cbrt(v) > 3.000001) return 6;
    if (fmax(2.0, 3.0) != 3.0) return 7;
    if (fmin(2.0, 3.0) != 2.0) return 8;
    v = 1.0 / 0.0;
    if (!isinf(v)) return 9;
    v = -0.0;
    if (!signbit(v)) return 10;
    if (signbit(fabs(v)) || fabs(v) != 0.0) return 11;

    puts("c99math ok");
    return 0;
}
