#ifndef DOPRNT_H
#define DOPRNT_H

#include <stdio.h>

#define	FL_LJUST	0x0001		/* left-justify field */
#define	FL_SIGN		0x0002		/* sign in signed conversions */
#define	FL_SPACE	0x0004		/* space in signed conversions */
#define	FL_ALT		0x0008		/* alternate form */
#define	FL_ZEROFILL	0x0010		/* fill with zero's */
#define	FL_SHORT	0x0020		/* optional h */
#define	FL_LONG		0x0040		/* optional l */
#define	FL_LONGDOUBLE	0x0080		/* optional L */
#define	FL_WIDTHSPEC	0x0100		/* field width is specified */
#define	FL_PRECSPEC	0x0200		/* precision is specified */
#define FL_SIGNEDCONV	0x0400		/* may contain a sign */
#define	FL_NOASSIGN	0x0800		/* do not assign (in scanf) */
#define	FL_NOMORE	0x1000		/* all flags collected */
#define	FL_LONGLONG	0x2000		/* optional ll */

extern int (*_doprnt_put)(int c);
extern FILE* _vfprintf_stream;
extern int _vfprintf_putc(int c);

#if _EM_LLSIZE == 8
extern char* _ll_compute(unsigned long long val, int base, char* s, int nrdigits);
#endif
extern int _vfprintf(const char* fmt, va_list ap);
/* The i51 formatter (i51/doprnt.c): its %e %f %g (i51/fltfmt.s,
 * or fltstub.c), of the item in _doprnt_fa, which put the item out through _doprnt_out(). */
struct _doprnt_fa {
	double v;
	int width, precision;
	unsigned char c, flags;
};
/* in the digit buffer, at offset 20 (i51/fltfmt.s does not use the
 * first 20 bytes: its number is in internal RAM) */
#define _doprnt_fa (*(struct _doprnt_fa*)(_doprnt_buf + 20))
extern void _doprnt_flt(void);
extern void _doprnt_out(int c);
extern unsigned char _doprnt_buf[32];
/* A finite binary64 can need 1,074 fractional places before it
 * terminates. The buffer also holds the integer digit, sign and point.
 * Width and requested zeroes beyond the exact value are streamed.
 */
#if _EM_DSIZE == 4
#define PRINTF_FLOAT_BUFSIZE 160
#else
#define PRINTF_FLOAT_BUFSIZE 1080
#endif

struct _printf_float_tail
{
	char* suffix;
	int zeroes;
};
extern char* _f_print_decimal(va_list* ap, int* flags, char* s, char c, int precision,
    struct _printf_float_tail* tail);

#if	ACKCONF_WANT_STDIO_FLOAT
char *_ecvt(long double value, int ndigit, int *decpt, int *sign);
char *_fcvt(long double value, int ndigit, int *decpt, int *sign);
#endif

#endif
