/* Independent byte oracle and diagnostics for the Modula-2 foreign-I/O gate. */
#include <stdlib.h>
#include <unistd.h>

#ifndef TRANSFER_BYTES
#define TRANSFER_BYTES 4096
#endif

/* Individual dimensions fit a 16-bit C int; the full object and I/O counts
 * exercise the wider pointer ABI on EM24. */
static unsigned char storage[TRANSFER_BYTES / 16][16];

void *testbuffer(void)
{
    return storage;
}

int testbytes(int wrong)
{
    size_t i;
    const unsigned char *buffer = (const unsigned char *)storage;
    for (i = 0; i < (size_t)TRANSFER_BYTES; i++)
    {
        unsigned char expected = (unsigned char)((i % 251) + 1);
        if (wrong && i == 17) expected ^= 1;
        if (buffer[i] != expected) return 0;
    }
    return 1;
}

void testfinish(int status)
{
    static const char passed[] = "M2 I/O widths: passed\n";
    static const char rejected[] = "M2 I/O widths: rejected wrong expectation\n";
    static const char failed[] = "M2 I/O widths: failed\n";
    const char *text;
    size_t length;
    if (status == 0) { text = passed; length = sizeof(passed) - 1; }
    else if (status == 91) { text = rejected; length = sizeof(rejected) - 1; }
    else { text = failed; length = sizeof(failed) - 1; }
    if (write(status == 2 ? 2 : 1, text, length) != (ssize_t)length) exit(3);
    exit(status);
}
