/* Adapter to test ACK's actual scanner with the host varargs ABI and libc. */
#include <stdarg.h>
#include <stdio.h>
#include "../../lang/cem/libcc.ansi/core/scanf/doscan.h"

static const unsigned char *input;
static int position;

static int get_input(void)
{
    if (!input[position])
        return EOF;
    return input[position++];
}

static void unget_input(int c)
{
    if (c != EOF)
        --position;
}

int ack_test_scan(const char *text, const char *format, ...)
{
    va_list args;
    int result;
    input = (const unsigned char *)text;
    position = 0;
    _doscan_get = get_input;
    _doscan_unget = unget_input;
    va_start(args, format);
    result = _doscan(format, args);
    va_end(args);
    return result;
}
