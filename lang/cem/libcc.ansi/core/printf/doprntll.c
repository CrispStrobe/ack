/*
 * doprntll.c - the formatter without float conversions but with long long,
 * for the platforms whose libc.a has neither (see _doprnt_flt in doprnt.c).
 */
#define ACKCONF_WANT_STDIO_FLOAT 0
#define ACKCONF_WANT_STDIO_LONG_LONG 1
#include "doprnt.c"
