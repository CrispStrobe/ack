/* Consume the packed ACK vararg, not a Darwin va_list. */
#include <stdarg.h>
#include "doprnt.h"

extern int ack_darwin_format_float(double, int, char*, int, int, int);

char* _f_print_decimal(va_list* ap, int* flags, char* out, char conversion,
    int precision, struct _printf_float_tail* tail)
{
    double value;
    int n;

    (void)tail;
    if (*flags & FL_LONGDOUBLE)
        value = (double)va_arg(*ap, long double);
    else
        value = va_arg(*ap, double);
    if (precision > 128)
        precision = 128;
    n = ack_darwin_format_float(value, *flags, out, conversion, precision,
                                PRINTF_FLOAT_BUFSIZE);
    return n < 0 ? (char*)0 : out + n;
}
