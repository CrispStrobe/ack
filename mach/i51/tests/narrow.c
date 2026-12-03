/* Narrowing and long shifts by constants (I51-PLAN M3.18): a long
 * expression of which only the low word or byte is used is computed in
 * words by mach/i51/be, and a long shifted by a constant count of 8 or
 * more moves whole bytes before the runtime's bit loop. Each result must
 * be what the long computation gives: against a shift by a count only
 * known at run time, a long kept in a volatile, and literal values. */
#include "test.h"

long gl = -1021131558L;
unsigned long gu = 0xC322C4DAUL;
int gi = -8017;
unsigned char gc = 0xA5;
volatile int cnt;
volatile long vl;
signed char arr[8];

#define SH(c) \
	cnt = c; \
	if ((gl >> c) != (gl >> cnt) || (gu >> c) != (gu >> cnt) \
	    || (gl << c) != (gl << cnt) || (gu << c) != (gu << cnt)) \
		fail(c);

static void shifts(void)
{
	SH(8) SH(9) SH(10) SH(11) SH(12) SH(13) SH(14) SH(15)
	SH(16) SH(17) SH(18) SH(19) SH(20) SH(21) SH(22) SH(23)
	SH(24) SH(25) SH(26) SH(27) SH(28) SH(29) SH(30) SH(31)
	if ((gl >> 8) != -3988796L || (gu >> 8) != 12788420UL || (gl << 8) != 583326208L)
		fail(108);
	if ((gl >> 13) != -124650L || (gu >> 13) != 399638UL || (gl << 13) != 1486569472L)
		fail(113);
	if ((gl >> 16) != -15582L || (gu >> 16) != 49954UL || (gl << 16) != -992346112L)
		fail(116);
	if ((gl >> 24) != -61L || (gu >> 24) != 195UL || (gl << 24) != -637534208L)
		fail(124);
	if ((gl >> 31) != -1L || (gu >> 31) != 1UL || (gl << 31) != 0L)
		fail(131);
}

int main(void)
{
	int sh = gc & 7;

	shifts();
	vl = (long)gi * gl;
	if ((int)((long)gi * gl) != (int)vl)
		fail(40);
	vl = gl + gi - (long)gc;
	if ((unsigned int)(gl + gi - (long)gc) != (unsigned int)vl)
		fail(41);
	vl = (gl | (long)gc) ^ ~(long)gi;
	if ((int)((gl | (long)gc) ^ ~(long)gi) != (int)vl)
		fail(42);
	vl = -gl & 0x7f7f7f7fL;
	if ((signed char)(-gl & 0x7f7f7f7fL) != (signed char)vl)
		fail(43);
	if ((int)((long)gi * gl) != 20742 || (unsigned int)(gl + gi - (long)gc) != 42212u
	    || (int)((gl | (long)gc) ^ ~(long)gi) != -9297
	    || (signed char)(-gl & 0x7f7f7f7fL) != 38)
		fail(44);
	arr[(unsigned char)((long)(unsigned char)((unsigned int)gc << sh) | (long)(unsigned char)gl) & 7] = 1;
	if (arr[2] != 1)
		fail(45);
	finished();
	return 0;
}
