/* Code paths of I51-PLAN M3.22 in mach/i51/be: loops with the test
 * moved to the bottom (continue and break, nested loops, signed and
 * unsigned tests), words in RAM minus one or a byte in place, stores
 * into idata variables that a later store replaces, a variable read
 * back after its store, bytes changed in place, and volatile variables
 * whose every access stays; locals initialised from constants (be
 * folds them) beside a chain of procedures whose eight locals a level
 * are not (led picks their static or frame variants); a switch whose
 * arms return constants (the word passes in R6:R7, not on the EM
 * stack). Every result must be what the plain C semantics give. */
#include "test.h"

static int w;                  /* file statics: idata */
static unsigned char b;
static unsigned char flags;
static volatile unsigned char vb;
static long total;

/* the test at the top, a continue jumping back to it */
static int odd_sum(int n)
{
	int i, s = 0;
	for (i = 0; i < n; i++)
	{
		if (!(i & 1))
			continue;
		s += i;
	}
	return s;
}

/* signed counts down past zero, a break out of the middle */
static int down(int from, int stop)
{
	int k = from, steps = 0;
	while (k > -5)
	{
		if (k == stop)
			break;
		k--;
		steps++;
	}
	return steps * 100 + k;
}

/* nested loops over bytes, an unsigned test */
static unsigned int grid(unsigned char rows, unsigned char cols)
{
	unsigned char r, c;
	unsigned int cells = 0;
	for (r = 0; r != rows; r++)
		for (c = 0; c < cols; c++)
			cells += r ^ c;
	return cells;
}

/* a word in a static variant's block minus one and minus a byte */
static unsigned int minus(unsigned int u, int n)
{
	unsigned int v = u, x = u;
	int i;
	for (i = 0; i < n; i++)
	{
		v--;
		x -= 7;
	}
	return v - x;
}

/* arms that return constants, and a value through a ternary */
static int pick(int k, int v)
{
	switch (k)
	{
		case 1: return 300;
		case 2: return -2;
		case 3: return v;
		case 5: return 0x1234;
		case 6: return 7;
		case 7: return 8;
		case 8: return 9;
		case 9: return 10;
		default: return k > 20 ? 21 : v + odd_sum(2);
	}
}

/* constants in locals: folded into the code */
static int consts(int x)
{
	int p = 2, q = 3, r = 7, zero = 0;
	int y = x * p + q;
	if (x > 100)
		zero = 1;               /* stored twice: not a constant */
	return y * r + zero;
}

/* eight words a level from the argument: four levels hold more than
 * the idata blocks would */
static int c4(int x)
{
	int p = x + 1, q = p * 2, r = q - x, s = r ^ 5, t = s & 12, u = t + p, v = u - q, w = v | 3;
	return p + q + r + s + t + u + v + w;
}
static int c3(int x)
{
	int p = x + 2, q = p * 3, r = q - x, s = r ^ 6, t = s & 10, u = t + p, v = u - q, w = v | 1;
	return c4(x + 1) + p + q + r + s + t + u + v + w;
}
static int c2(int x)
{
	int p = x + 3, q = p * 2, r = q - x, s = r ^ 9, t = s & 7, u = t + p, v = u - q, w = v | 2;
	return c3(x + 1) + p + q + r + s + t + u + v + w;
}
static int c1(int x)
{
	int p = x + 4, q = p * 3, r = q - x, s = r ^ 3, t = s & 15, u = t + p, v = u - q, w = v | 4;
	return c2(x + 1) + p + q + r + s + t + u + v + w;
}

int main(void)
{
	unsigned int i;

	ASSERT(odd_sum(0) == 0 && odd_sum(1) == 0 && odd_sum(10) == 25);
	ASSERT(down(3, 1) == 201 && down(3, 99) == 8 * 100 - 5 && down(-7, 0) == -7);
	ASSERT(grid(0, 5) == 0 && grid(3, 4) == 18 && grid(16, 16) == 1920);
	ASSERT(minus(0x0105, 1) == 6 && minus(3, 5) == 30 && minus(0, 0) == 0);

	/* idata words in place */
	w = 0x100;
	w--;                         /* borrow from the high byte */
	ASSERT(w == 0xff);
	w -= 0x7f;
	ASSERT(w == 0x80);
	w -= 0x81;                   /* below zero */
	ASSERT(w == -1);
	w = 3;
	for (i = 0; i < 300; i++)
		w--;
	ASSERT(w == -297);

	/* stores replaced before any read, a read after a store */
	b = 1;
	b = 2;
	b = b + 3;
	ASSERT(b == 5);
	b = 200;
	b += 100;                    /* wraps at 8 bits */
	ASSERT(b == 44);

	/* bytes changed in place */
	flags = 0x0f;
	flags |= 0x80;
	flags &= 0xfe;
	flags ^= 0x22;
	ASSERT(flags == 0xac);
	flags++;
	flags--;
	flags--;
	ASSERT(flags == 0xab);

	/* volatile: every store and read stays */
	vb = 1;
	vb = 2;
	ASSERT(vb == 2);
	vb = vb + 1;
	ASSERT(vb == 3);

	ASSERT(pick(1, 0) == 300 && pick(2, 0) == -2 && pick(3, 44) == 44 && pick(5, 0) == 0x1234);
	ASSERT(pick(6, 0) == 7 && pick(9, 0) == 10 && pick(4, 5) == 6 && pick(30, 5) == 21);
	ASSERT(consts(5) == 91 && consts(-3) == -21 && consts(101) == 1436);
	ASSERT(c1(1) == 200 && c1(10) == 349);

	total = 0;
	for (i = 1; i <= 20; i++)
		total += (long)i * i;
	ASSERT(total == 2870L);

	finished();
	return 0;
}
