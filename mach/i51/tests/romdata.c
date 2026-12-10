/* Read-only data in code memory (mach/i51/README, section 9; be.c,
 * rodata_scan): objects of this file that are only read -- directly,
 * indexed, as the source of a block copy or as the buffer of write --
 * live in code memory and are read with MOVC; objects whose address
 * escapes, that are written or that other files can name stay in xdata.
 * Every value must be what the plain C semantics give. */
#include "test.h"

static const unsigned char sq[16] = {
	0, 1, 4, 9, 16, 25, 36, 49, 64, 81, 100, 121, 144, 169, 196, 225
};
static const int powers[6] = { 1, 10, 100, 1000, 10000, -32768 };
static const long big[3] = { 0x12345678L, -1L, 0x00ff00ffL };
static const char hex[] = "0123456789abcdef";
static const struct pt { int x, y; char tag; } corner = { -7, 300, 'c' };
static const char odd[] = "seven!";     /* 7 bytes: an odd copy */
static const char empty[] = "";
/* the address escapes: stays in xdata */
static const char shared[] = "xdata";
static const char* volatile escape;
/* written: stays in xdata */
static int table[4] = { 4, 3, 2, 1 };
/* exported: other files may name it */
const int visible[2] = { 11, 22 };

static unsigned int sumsq(unsigned int n)
{
	unsigned int i, s = 0;
	for (i = 0; i < n; i++)
		s += sq[i];
	return s;
}

static char digit(unsigned int v)
{
	return hex[v & 0xf];
}

static int power(int i)
{
	return powers[i];
}

int main(void)
{
	struct pt p;
	char buf[sizeof odd];
	char tmp[] = "local";               /* initialised from a string */
	unsigned int i;
	long l;

	ASSERT(sumsq(16) == 1240 && sumsq(0) == 0 && sq[15] == 225);
	ASSERT(digit(0) == '0' && digit(10) == 'a' && digit(0x1f) == 'f');
	ASSERT(power(0) == 1 && power(3) == 1000 && power(5) == -32768);
	ASSERT(big[0] == 0x12345678L && big[1] == -1L && big[2] == 0x00ff00ffL);
	for (i = 0, l = 0; i < 3; i++)
		l ^= big[i];
	ASSERT(l == (0x12345678L ^ -1L ^ 0x00ff00ffL));

	p = corner;
	ASSERT(p.x == -7 && p.y == 300 && p.tag == 'c');
	for (i = 0; i < sizeof odd; i++)
		buf[i] = odd[i];
	ASSERT(buf[0] == 's' && buf[5] == '!' && buf[6] == 0);
	ASSERT(tmp[0] == 'l' && tmp[4] == 'l' && tmp[5] == 0);
	tmp[0] = 'L';
	ASSERT(tmp[0] == 'L');
	ASSERT(empty[0] == 0);
	ASSERT(write(1, empty, 0) == 0);
	for (i = 0; i < 16; i++)            /* an indexed buffer (writehex) */
		ASSERT(write(1, &hex[i], 0) == 0);

	escape = shared;
	ASSERT(escape[0] == 'x' && escape[4] == 'a');

	for (i = 0; i < 4; i++)
		table[i] += powers[i];
	ASSERT(table[0] == 5 && table[1] == 13 && table[2] == 102 && table[3] == 1001);
	ASSERT(visible[0] + visible[1] == 33);

	finished();
	return 0;
}
