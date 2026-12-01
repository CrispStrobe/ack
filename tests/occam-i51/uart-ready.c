#include "unixio.h"
#ifndef WRONG_EXPECTATION
#define WRONG_EXPECTATION 0
#endif

int main(void)
{
    int expected = WRONG_EXPECTATION ? 0 : OCM_NOT_READY;
    if (ocm_getc_nowait(0) != expected) return 91;
    if (ocm_getc_nowait(0) != expected) return 92;
    return 0;
}
