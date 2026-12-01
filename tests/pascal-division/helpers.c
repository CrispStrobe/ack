#include <limits.h>
#include <stdio.h>
#include <stdlib.h>

int _dvi(unsigned int, unsigned int);
long _dvil(unsigned long, unsigned long);
int _mdi(int, int);
long _mdil(long, long);

#ifdef HOST_TEST
static void division_checks(int mask) { (void)mask; }
#else
void division_checks(int);
#endif

static int last_trap, trap_count;
void _trp(int number)
{
    last_trap = number;
    ++trap_count;
}

struct int_case {
    unsigned int dividend_bits, divisor_bits;
    int dividend, divisor, quotient, remainder, trap;
};
struct long_case {
    unsigned long dividend_bits, divisor_bits;
    long dividend, divisor, quotient, remainder;
    int trap;
};
#include "vectors.h"

int main(void)
{
    int n, failures = 0;
    /* In EM this enables every trap, including ECONV.  C startup normally
     * masks conversion and signed-overflow traps.  Restore that startup
     * mask before using libc output; only the helper controls need it. */
    division_checks(0);
    for (n = 0; n < sizeof(int_cases) / sizeof(int_cases[0]); ++n) {
        struct int_case *c = &int_cases[n];
        int result;
        last_trap = trap_count = 0;
        result = _dvi(c->divisor_bits, c->dividend_bits);
        if (result != c->quotient || last_trap != c->trap ||
            trap_count != (c->trap != 0)) ++failures;
        if (c->divisor > 0) {
            last_trap = trap_count = 0;
            if (_mdi(c->divisor, c->dividend) != c->remainder || trap_count)
                ++failures;
        }
    }
    for (n = 0; n < sizeof(long_cases) / sizeof(long_cases[0]); ++n) {
        struct long_case *c = &long_cases[n];
        long result;
        last_trap = trap_count = 0;
        result = _dvil(c->divisor_bits, c->dividend_bits);
        if (result != c->quotient || last_trap != c->trap ||
            trap_count != (c->trap != 0)) ++failures;
        if (c->divisor > 0) {
            last_trap = trap_count = 0;
            if (_mdil(c->divisor, c->dividend) != c->remainder || trap_count)
                ++failures;
        }
    }
    division_checks(1336);
    if (failures) {
        puts("Pascal division helpers: failed");
        exit(1);
    }
    puts("Pascal division helpers: passed");
    exit(0);
    return 0;
}
