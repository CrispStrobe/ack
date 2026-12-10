#include "test.h"

/* No CRT in this file (this includes stdio and stdlib!). */

void finished(void)
{
    static const char s[] = "@@FINISHED\n";
    write(1, s, sizeof(s)-1);
    _exit(0);
}

/* The digits one at a time, each straight from the constant table: no
 * buffer, so on i51 every write in this file reads code memory and the
 * program needs no other write (mach/i51/README, section 9). */
void writehex(unsigned int code)
{
    static const char hex[] = "0123456789abcdef";
    int shift = sizeof(code) * 8 - 4;

    while (shift > 0 && (code >> shift) == 0)
        shift -= 4;
    for (;;)
    {
        write(1, &hex[(code >> shift) & 0xf], 1);
        if (shift == 0)
            break;
        shift -= 4;
    }
}

void fail(unsigned int code)
{
    static const char fail_msg[] = "@@FAIL 0x";
    static const char nl_msg[] = "\n";

    write(1, fail_msg, sizeof(fail_msg)-1);
    writehex(code);
    write(1, nl_msg, sizeof(nl_msg)-1);
}
