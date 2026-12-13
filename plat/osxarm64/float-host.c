/* Fixed-signature conversions on the Darwin side. No ACK va_list or FILE
 * crosses this boundary. Use the C numeric locale regardless of host locale. */
#include <errno.h>
#include <locale.h>
#include <stdio.h>
#include <stdlib.h>
#include <xlocale.h>
#include "doprnt.h"

int ack_host_format_float(double value, int flags, char* out, int conversion,
                          int precision, int capacity)
{
    char fmt[8], *p = fmt;
    int n;
    locale_t locale;

    if (capacity <= 0 || precision < 0 || precision > ACK_DOPRNT_MAXPREC)
        return -1;
    switch (conversion) {
        case 'f': case 'e': case 'E': case 'g': case 'G': break;
        default: return -1;
    }
    locale = newlocale(LC_NUMERIC_MASK, "C", NULL);
    if (!locale)
        return -1;
    *p++ = '%';
    if (flags & FL_SIGN) *p++ = '+';
    else if (flags & FL_SPACE) *p++ = ' ';
    if (flags & FL_ALT) *p++ = '#';
    *p++ = '.';
    *p++ = '*';
    *p++ = conversion;
    *p = '\0';
    n = snprintf_l(out, capacity, locale, fmt, precision, value);
    freelocale(locale);
    return n >= 0 && n < capacity ? n : -1;
}

double ack_host_strtod(const char* input, char** end, int* range)
{
    locale_t locale = newlocale(LC_NUMERIC_MASK, "C", NULL);
    double result;
    int saved;

    if (!locale) {
        if (end) *end = (char*)input;
        *range = 1;
        return 0.0;
    }
    saved = errno;
    errno = 0;
    result = strtod_l(input, end, locale);
    *range = errno == ERANGE;
    freelocale(locale);
    errno = saved;
    return result;
}
