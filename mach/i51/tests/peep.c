/* Code paths of I51-PLAN M3.21 in mach/i51/be and the runtime: long and
 * float equality against constants compared inline (at most five in a
 * file, and no other float compare), short copies from a data label
 * (.bcopy, an array of odd size from a string), a leaf taking three or
 * more argument bytes through .sfargi, words plus or minus one in place,
 * a long made from a word known not to be negative, and the peephole's
 * dead code (stores before ret, unused A and registers). Every result
 * must be what the plain C semantics give. */
#include "test.h"

static long lv[4] = { 0x12345678L, 0x00010000L, -139999L, 0L };
static float fv[5];
static const char text[] = "Peep!";      /* 6 bytes: odd copy + 1 */
static struct pt { int x, y; char tag; } origin = { 3, -4, 'o' };
static struct pt copy;
static int calls;

/* long == constant, the constants' bytes partly zero: zeq and zne */
static int lmatch(long x)
{
	if (x == 0x12345678L)
		return 1;
	if (x != 0x00010000L)
	{
		if (x == -139999L)
			return 3;
		return 4;
	}
	return 2;
}

/* float == constant: bits against 1.5, sign-insensitive against 0 */
static int fmatch(float f)
{
	if (f == 0.0f)
		return 0;
	if (f == 1.5f)
		return 1;
	if (f == -2.25f)
		return 2;
	return 3;
}

/* a leaf with six argument bytes */
static int leaf3(int a, int b, int c)
{
	return a * 100 + b * 10 + c;
}

/* a word in a static variant's block plus and minus one, the values
 * used after; a store nothing reads before ret */
static unsigned int steps(unsigned int u, int n)
{
	unsigned int v = u, w;
	int i;
	for (i = 0; i < n; i++)
		v++;
	w = v;
	for (i = 0; i < n; i++)
		w--;
	u = v - w;
	calls++;
	return u;
}

/* a long from a comparison (0 or 1): no sign to extend */
static long below(long a, long b)
{
	return (long)(a < b) & (a >> 1 | 1);
}

int main(void)
{
	char s[sizeof text];
	struct pt local;
	float z, nz;
	unsigned int i;
	union { unsigned long u; float f; } nan;

	ASSERT(lmatch(lv[0]) == 1 && lmatch(lv[1]) == 2 && lmatch(lv[2]) == 3);
	ASSERT(lmatch(lv[3]) == 4 && lmatch(0x12345679L) == 4 && lmatch(0x00010001L) == 4);
	ASSERT(lmatch(0x01010000L) == 4 && lmatch(-139998L) == 4);

	z = 0.0f;
	nz = -z;
	fv[0] = 1.5f;
	fv[1] = -2.25f;
	fv[2] = 1.5000001f;
	fv[3] = 1e-40f;              /* a subnormal: not 0 */
	nan.u = 0x7fc00000UL;
	fv[4] = nan.f;               /* a NaN: equal to nothing */
	ASSERT(fmatch(z) == 0 && fmatch(nz) == 0 && fmatch(fv[0]) == 1);
	ASSERT(fmatch(fv[1]) == 2 && fmatch(fv[2]) == 3 && fmatch(-fv[0]) == 3);
	ASSERT(fmatch(fv[4]) == 3);

	{
		char t[] = "odd";            /* 4 bytes */
		char u[] = "seven!!";        /* 8 bytes */
		ASSERT(t[0] == 'o' && t[2] == 'd' && t[3] == 0);
		ASSERT(u[0] == 's' && u[6] == '!' && u[7] == 0);
	}
	for (i = 0; i < sizeof text; i++)
		s[i] = text[i];
	ASSERT(s[0] == 'P' && s[4] == '!' && s[5] == 0);
	local = origin;
	copy = origin;
	ASSERT(local.x == 3 && local.y == -4 && local.tag == 'o');
	ASSERT(copy.x == 3 && copy.y == -4 && copy.tag == 'o');

	ASSERT(leaf3(1, 2, 3) == 123 && leaf3(-1, 0, 9) == -91);

	ASSERT(steps(0x00ff, 1) == 1 && steps(0xffff, 3) == 3 && steps(0x0100, 0) == 0);
	ASSERT(steps(0x01fe, 260) == 260 && calls == 4);

	ASSERT((int)below(-5L, 7L) == 1 && below(7L, -5L) == 0L && (int)below(70000L, 70001L) == 1);

	finished();
	return 0;
}
