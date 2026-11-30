#include <stdio.h>
static double values[] = { -0.0, -0.0 * 1.0, -0.0 / 1.0, -0.0 + -0.0,
    -0.0 - 0.0, -1.0e-320 * 1.0e-10, (double)-0.0f, (double)(float)-1.0e-100 };
int main(void) {
    union { double d; unsigned long u[2]; } bits;
    int i, failed = 0;
    for (i=0; i<8; i++) {
        bits.d=values[i];
        printf("%d %08lx%08lx\n", i, bits.u[1], bits.u[0]);
        if (bits.u[1] != 0x80000000UL || bits.u[0] != 0) ++failed;
    }
    return failed;
}
