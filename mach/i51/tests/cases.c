/* Code paths of I51-PLAN M3.19 in mach/i51/be: case jumps inline (dense
 * and sparse, values in several high bytes, negative, a char index, a
 * constant index, a table that stays with the runtime), the resume label
 * of setjmp as a constant, a sum only stored as a byte, file variables
 * in idata read lazily around calls and stores, and moves into
 * registers nothing reads. Every result must be what the plain EM
 * semantics give. */
#include <setjmp.h>
#include "test.h"

static int dense(int i)
{
	switch (i)
	{
		case 2: return 20;
		case 3: return 30;
		case 4: return 20;
		case 6: return 60;
		default: return -1;
	}
}

static int sparse(int i)
{
	switch (i)
	{
		case -1000: return 1;
		case -1: return 2;
		case 0: return 3;
		case 255: return 4;
		case 256: return 5;
		case 300: return 6;
		case 0x7fff: return 7;
		default: return 0;
	}
}

static int bychar(unsigned char c)
{
	switch (c)
	{
		case 'a': return 1;
		case 'z': return 2;
		case 200: return 3;
		default: return 0;
	}
}

/* more targets than be inlines: the runtime's table */
static int big(int i)
{
	switch (i)
	{
		case 1: return 11; case 2: return 12; case 3: return 13;
		case 4: return 14; case 5: return 15; case 6: return 16;
		case 7: return 17; case 8: return 18; case 9: return 19;
		case 10: return 20; case 11: return 21; case 12: return 22;
		case 13: return 23; case 14: return 24;
		default: return 0;
	}
}

/* a switch on a constant after inlining or folding */
static int fixed(void)
{
	int k = 3;
	switch (k)
	{
		case 3: return 33;
		default: return 0;
	}
}

static unsigned char bytes[2];
static unsigned char c8;
static int w;

static int bump(void)
{
	c8 += 10;
	w += 100;
	return 1;
}

static int pair(int a, int b)
{
	return a * 1000 + b;
}

static jmp_buf env;

static void leave(int v)
{
	longjmp(env, v);
}

int main(void)
{
	int i, n = 0;
	unsigned char k = 250;
	volatile int r;

	for (i = 0; i < 8; i++)
		n += dense(i);
	ASSERT(n == -1 - 1 + 20 + 30 + 20 - 1 + 60 - 1);
	ASSERT(sparse(-1000) == 1 && sparse(-1) == 2 && sparse(0) == 3);
	ASSERT(sparse(255) == 4 && sparse(256) == 5 && sparse(300) == 6);
	ASSERT(sparse(0x7fff) == 7 && sparse(1) == 0 && sparse(-999) == 0);
	ASSERT(sparse(44) == 0 && sparse(0x7ffe) == 0 && sparse(-256) == 0);
	ASSERT(bychar('a') == 1 && bychar('z') == 2 && bychar(200) == 3);
	ASSERT(bychar('b') == 0 && bychar(0) == 0);
	ASSERT(big(1) == 11 && big(14) == 24 && big(15) == 0 && big(0) == 0);
	ASSERT(fixed() == 33);

	/* a byte sum: only its low byte is stored */
	bytes[0] = k;
	bytes[1] = bytes[0] + 10;
	ASSERT(bytes[1] == 4);
	c8 = 7;
	c8 = c8 + 255;
	ASSERT(c8 == 6);

	/* lazily read variables are read before a call changes them: ACK
	 * pushes the last argument first, before bump() runs (the order is
	 * the compiler's: SDCC calls bump() first) */
	c8 = 1;
	w = 2;
#if defined(__SDCC)
	ASSERT(pair(bump(), c8) == 1011 && c8 == 11);
	ASSERT(pair(bump(), w) == 1202 && w == 202);
#else
	ASSERT(pair(bump(), c8) == 1001 && c8 == 11);
	ASSERT(pair(bump(), w) == 1102 && w == 202);
#endif
	n = w;
	w = 5;
	ASSERT(n == 202 && w == 5);

	/* setjmp's resume address; longjmp's value, 0 made 1 */
	r = setjmp(env);
	if (r == 0)
		leave(0);
	ASSERT(r == 1);
	r = setjmp(env);
	if (r == 0)
		leave(-5);
	ASSERT(r == -5);
	finished();
	return 0;
}
