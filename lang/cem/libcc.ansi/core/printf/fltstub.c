/*
 * fltstub.c - no %e %f %g for the i51 formatter (i51/doprnt.c)
 *
 * The integer formatter's floating conversions when no file of the
 * program passed a floating value to a variadic function: nothing is
 * printed (the value is taken from the arguments all the same). The
 * real ones are in i51/fltfmt.s (libfp.a); see there.
 */

#include <stdio.h>
#include <stdarg.h>
#include "doprnt.h"

#if ACKCONF_WANT_STDIO

void _doprnt_flt(void)
{
}

#endif
