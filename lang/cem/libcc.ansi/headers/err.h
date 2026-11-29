/*
 * err.h - four-function subset of BSD-style error reporting
 *
 * ACK omits the program-name prefix and does not provide the v* variants.
 */

#ifndef _ERR_H
#define _ERR_H

#include <stdarg.h>

extern void err(int _eval, const char* _fmt, ...);
extern void errx(int _eval, const char* _fmt, ...);
extern void warn(const char* _fmt, ...);
extern void warnx(const char* _fmt, ...);

#endif
