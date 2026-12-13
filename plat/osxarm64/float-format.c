/* Consume the packed ACK vararg, not a Darwin va_list. */
#include <float.h>
#include <stdarg.h>
#include "doprnt.h"

extern int ack_darwin_format_float(double, int, char*, int, int, int);

char* _f_print(va_list* ap, int flags, char* out, char conversion, int precision)
{
    double value;
    int n;

    if (flags & FL_LONGDOUBLE)
        value = (double)va_arg(*ap, long double);
    else
        value = va_arg(*ap, double);
    n = ack_darwin_format_float(value, flags, out, conversion, precision,
                                ACK_DOPRNT_FLOAT_BUFSIZE);
    return n < 0 ? (char*)0 : out + n;
}
