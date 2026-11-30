/* Native production-source reproducer. Only the host va_list ABI is adapted. */
#include <ctype.h>
#include <stdio.h>
#include <stdarg.h>
#include <stdlib.h>
#include <string.h>
#include <limits.h>

typedef va_list *ack_native_va_list;
#define va_list ack_native_va_list
#undef va_arg
#define va_arg(a, t) __builtin_va_arg(*(a), t)
#define _vfprintf ack_probe_vfprintf
#define _EM_WSIZE __SIZEOF_INT__
#define _EM_LSIZE __SIZEOF_LONG__
#define _EM_PSIZE __SIZEOF_POINTER__
#define _EM_LLSIZE 8
#define ACKCONF_WANT_STDIO 1
#define ACKCONF_WANT_STDIO_FLOAT 0
char* _i_compute(unsigned long, int, char*, int);
#include "doprnt.c"
#include "icompute.c"
#undef _vfprintf
#undef va_list
#undef va_arg
#define va_arg(a, t) __builtin_va_arg(a, t)

static char output[512];
static int length;

static int capture(int c)
{
    if (length >= (int)sizeof(output) - 1)
        return -1;
    output[length++] = c;
    return 0;
}

static int format(const char *fmt, ...)
{
    va_list ap;
    int result;
    length = 0;
    _doprnt_put = capture;
    va_start(ap, fmt);
    result = ack_probe_vfprintf(fmt, &ap);
    va_end(ap);
    output[length] = 0;
    return result;
}

int main(int argc, char **argv)
{
    int result, failed = 0;
    if (argc > 1 && strcmp(argv[1], "minimum") == 0)
    {
        const char *expected = sizeof(long) == 8
            ? "-9223372036854775808" : "-2147483648";
        result = format("%ld", LONG_MIN);
        printf("LONG_MIN return=%d output=%s\n", result, output);
        return result != (int)strlen(expected) || strcmp(output, expected) != 0;
    }
    result = format("%.129d", 7);
    printf("precision=129 return=%d bytes=%d expected=129\n", result, length);
    failed |= result != 129 || length != 129 || output[length - 1] != '7';
    result = format("%.256llu", 42ULL);
    printf("precision=256 return=%d bytes=%d expected=256\n", result, length);
    failed |= result != 256 || length != 256
        || strcmp(output + length - 2, "42") != 0;
    return failed;
}
