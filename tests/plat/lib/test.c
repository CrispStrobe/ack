#include "test.h"

/* No CRT in this file (this includes stdio and stdlib!). */

void finished(void)
{
    static const char s[] = "@@FINISHED\n";
    write(1, s, sizeof(s)-1);
    _exit(0);
}

/* The digits high first, each written straight from the constant table
 * (recursion, no buffer): on i51 every write in this file then reads
 * code memory and a test needs no other write (mach/i51/README, 9). */
void writehex(unsigned int code)
{
    static const char hex[] = "0123456789abcdef";

    if (code > 0xf)
        writehex(code >> 4);
    write(1, &hex[code & 0xf], 1);
}

void fail(unsigned int code)
{
    static const char fail_msg[] = "@@FAIL 0x";
    static const char nl_msg[] = "\n";

    write(1, fail_msg, sizeof(fail_msg)-1);
    writehex(code);
    write(1, nl_msg, sizeof(nl_msg)-1);
}
