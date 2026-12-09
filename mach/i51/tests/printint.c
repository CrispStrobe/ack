/* printf's integer conversions on the i51 platforms (I51-PLAN M3.27;
 * lang/cem/libcc.ansi/i51/doprnt.c): flags, width, precision, h and l.
 * No floating value is passed to a variadic function, so the program
 * links no float conversions: it must fit the parts with 8 KB of code.
 * The expected strings are glibc's for the same 16-bit int and 32-bit
 * long values. */
#include <stdio.h>
#include <string.h>
#include "test.h"

static char buf[24];

static void I(const char* fmt, int v, const char* s)
{
	ASSERT(sprintf(buf, fmt, v) == strlen(s) && strcmp(buf, s) == 0);
}

static void L(const char* fmt, long v, const char* s)
{
	ASSERT(sprintf(buf, fmt, v) == strlen(s) && strcmp(buf, s) == 0);
}

int main(void)
{
	int n;

	I("%d", -32768, "-32768");
	I("%5d|", 42, "   42|");
	I("%-5d|", -42, "-42  |");
	I("%05d", -42, "-0042");
	I("%+d", 7, "+7");
	I("% d", 7, " 7");
	I("%.3d", 5, "005");
	I("%.0d", 0, "");
	I("%u", 65535, "65535");
	I("%x", 48879, "beef");
	I("%#X", 48879, "0XBEEF");
	I("%#o", 8, "010");
	I("%#o", 0, "0");
	I("%08.3x", 31, "     01f");
	I("%#x", 0, "0");
	I("%b", 5, "101");
	L("%ld", -2147483648L, "-2147483648");
	L("%lu", -1L, "4294967295");
	L("%lx", -559038737L, "deadbeef");
	L("%lo", 342391L, "1234567");
	L("%+12ld|", 123456789L, "  +123456789|");
	L("%-#12lx|", 74565L, "0x12345     |");
	L("%.8lu", 77L, "00000077");
	ASSERT(sprintf(buf, "%*d|", -6, 5) == 7 && strcmp(buf, "5     |") == 0);
	ASSERT(sprintf(buf, "%.*d|", 4, 3) == 5 && strcmp(buf, "0003|") == 0);
	ASSERT(sprintf(buf, "%c%s%%%5.2s|%n", 'a', "bc", "xyz", &n) == 10
	    && n == 10 && strcmp(buf, "abc%   xy|") == 0);
	ASSERT(sprintf(buf, "%s", (char*)0) == 6 && strcmp(buf, "(null)") == 0);
	ASSERT(snprintf(buf, 4, "%d", 12345) == 5 && strcmp(buf, "123") == 0);
	ASSERT(printf("%-3d|%3u\n", -1, 7u) == 8);
	ASSERT(puts("puts") >= 0);
	finished();
	return 0;
}
