#include <cpm.h>
#include <stdio.h>

/* A direct C control for the same real BDOS ABI used by the Occam adapter. */
int main(void)
{
    static const unsigned char expected[] = {0, 255, 'Q'};
    unsigned int i;
    for (i = 0; i < sizeof(expected); ++i) {
        if (!cpm_const() || cpm_conio(0xff) != expected[i]) {
            puts("BDOS byte mismatch");
            return 91;
        }
    }
    if (cpm_const() || cpm_conio(0xff) != 0) {
        puts("BDOS readiness mismatch");
        return 92;
    }
    puts("BDOS input passed");
    return 0;
}
