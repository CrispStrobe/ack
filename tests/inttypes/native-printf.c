/* Exercise the actual formatter using the host's variadic calling convention.
 * ACK's va_list is a pointer, while some native hosts use an array or struct.
 * Point at a real host va_list so helpers advance the original object without
 * copying its representation. Only the include below sees the adapted type.
 */
#include <ctype.h>
#include <limits.h>
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

typedef va_list* ack_test_va_list;
#define va_list ack_test_va_list
#undef va_arg
#define va_arg(ap, type) __builtin_va_arg(*(ap), type)
#define _vfprintf ack_test_vfprintf
#define _doprnt_put ack_test_put

extern char* _i_compute(unsigned long, int, char*, int);
#ifndef ACK_FORMATTER_SOURCE
#define ACK_FORMATTER_SOURCE "../../lang/cem/libcc.ansi/core/printf/doprnt.c"
#endif
/* Retained formatter revisions call the older floating helper. */
extern char* _f_print(va_list* ap, int flags, char* s, char c, int precision);
#include ACK_FORMATTER_SOURCE

/* These are integer-only tests, including the dispatcher built with float
 * support. Never substitute the host's float formatter as a production test.
 */
#if ACKCONF_WANT_STDIO_FLOAT
char* _f_print(va_list* ap, int flags, char* s, char c, int precision)
{
    (void)ap; (void)flags; (void)s; (void)c; (void)precision;
    abort();
}

struct _printf_float_tail;
char* _f_print_decimal(va_list* ap, int* flags, char* s, char c, int precision,
    struct _printf_float_tail* tail)
{
    (void)ap; (void)flags; (void)s; (void)c; (void)precision; (void)tail;
    abort();
}
#endif

#undef _vfprintf
#undef _doprnt_put
#undef va_list
#undef va_arg
#define va_arg(ap, type) __builtin_va_arg(ap, type)

static char* output;
static int output_count, output_limit, output_calls;

static int capture(int c)
{
    output_calls++;
    if (output_limit >= 0 && output_count == output_limit)
        return 1;
    output[output_count++] = c;
    return 0;
}

static void begin_capture(char* buffer, int limit)
{
    output = buffer;
    output_count = output_calls = 0;
    output_limit = limit;
    ack_test_put = capture;
}

int ack_test_sprintf(char* buffer, const char* format, ...)
{
    va_list ap;
    int result;
    begin_capture(buffer, -1);
    va_start(ap, format);
    result = ack_test_vfprintf(format, &ap);
    va_end(ap);
    output[output_count] = '\0';
    return result;
}

int ack_test_failing_printf(char* buffer, int limit, int* calls,
    const char* format, ...)
{
    va_list ap;
    int result;
    begin_capture(buffer, limit);
    va_start(ap, format);
    result = ack_test_vfprintf(format, &ap);
    va_end(ap);
    output[output_count] = '\0';
    *calls = output_calls;
    return result;
}
