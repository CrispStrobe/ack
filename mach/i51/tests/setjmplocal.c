/* Locals of a procedure that calls setjmp in the variable pool (I51-PLAN
 * M3.23): the front end names no register candidates there, mach/i51/be
 * takes the word locals that are only read and written whole. longjmp
 * puts the pool back as it was at the setjmp, so a local not changed
 * since keeps its value however the procedures in between used the
 * pool; a volatile one (word or byte) keeps the value stored last, so it
 * stays in the frame. */
#include <setjmp.h>
#include "test.h"

static jmp_buf env;

/* uses the pool itself, and leaves by longjmp without restoring it */
static void deep(int n)
{
	int a = n * 3, b = a + 1, c;

	for (c = 0; c < 5; c++)
	{
		a += c;
		b ^= a;
	}
	if (n)
		deep(n - 1);
	else
		longjmp(env, a + b);
}

static int target(int x)
{
	int i, k = x * 2, sum = 0, r;
	volatile int v = 1;
	volatile unsigned char vb = 2;

	for (i = 0; i < 3; i++)
		sum += k;
	r = setjmp(env);
	if (r == 0)
	{
		v = 7;
		vb = 9;
		deep(3);
		return -1;
	}
	ASSERT(r == 25);
	ASSERT(v == 7 && vb == 9);
	for (i = 0; i < 2; i++)
		sum += k + i;
	return k + sum + v + vb;
}

/* a local array: an element written through a pointer is read whole */
static int arrays(int x)
{
	int a[3], j, s = 0;
	int* p = a;

	a[0] = x;
	a[1] = x + 1;
	a[2] = x + 2;
	p[1] = 50;
	if (setjmp(env) == 0)
		longjmp(env, 1);
	for (j = 0; j < 3; j++)
		s += a[j];
	return s + a[1] + a[1];
}

int main(void)
{
	ASSERT(target(5) == 10 + 30 + 10 + 11 + 7 + 9);
	ASSERT(arrays(4) == 4 + 50 + 6 + 100);
	finished();
	return 0;
}
