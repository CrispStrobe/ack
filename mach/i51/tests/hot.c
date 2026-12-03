/* Code paths of I51-PLAN M3.20 in mach/i51/be and the runtime: a setjmp
 * target that keeps its arguments in the variable pool while callees
 * with frames change the pool before longjmp, pointers in the pool used
 * by lil/sil, a multiply by a byte constant with values live in
 * registers, the code-memory readers inline, and long shifts by a count
 * only known at run time (whole bytes first). Every result must be what
 * the plain C semantics give. */
#include <setjmp.h>
#include "test.h"

#if defined(__i51)
#include <i51code.h>
#else
#define CODE_TABLE(type, name) const type name
#define CODE_READ8(name, i) ((name)[i])
#define CODE_READ16(name, i) ((name)[i])
#endif

static jmp_buf env;
static int depth;

/* Recursive, so a frame: its register variables live in the pool and
 * are not restored when longjmp leaves it. */
static int churn(int n, int a)
{
	register int x = a * 7, y = a + 3, z = n;
	int r;
	if (n == 0)
	{
		depth++;
		longjmp(env, x + y + z);
	}
	r = churn(n - 1, x ^ y);
	return r + x + y + z;
}

/* The setjmp target: its arguments in the pool, read through (lil)
 * and stored through (sil) after the longjmp. */
static int target(int* p, int* q, int n)
{
	int r = setjmp(env);
	if (r == 0)
		churn(n, *p);
	*q = *p + 1;
	*p = r;
	p++;
	q++;
	*q = *p;
	return r;
}

/* Recursive with pool variables of its own around the setjmp target:
 * they must survive the longjmp. */
static int outer(int k)
{
	register int u = k * 3, v = k + 1000, t = 0;
	int buf[2], out[2];
	if (k > 0)
		t = outer(k - 1);
	buf[0] = k;
	buf[1] = 77;
	out[0] = out[1] = 0;
	t += target(buf, out, 3);
	ASSERT(out[0] == k + 1 && out[1] == 77 && buf[1] == 77);
	ASSERT(u == k * 3 && v == k + 1000);
	return t + u + v;
}

/* lil and sil on pointers kept in the pool, in a frame */
static int walk(int* p, int* q, int n)
{
	int s = 0;
	if (n > 1)
		s = walk(p + 1, q + 1, n - 1);
	*q = *p * 2;
	s += *q;
	*p = *p + 1;
	return s;
}

static CODE_TABLE(unsigned char, wave)[8] = { 1, 2, 4, 8, 16, 32, 64, 255 };
static CODE_TABLE(unsigned int, words)[4] = { 1000, 2, 0xfedc, 40000u };

static int mul(int a, int b)
{
	/* a*3 and b*200 with the other values live in registers */
	return (a * 3 + b) ^ (b * 200 - a) ^ (a * 255);
}

static volatile int cnt;
static long lz;

/* references without the paths under test */
static unsigned int times(unsigned int a, unsigned int c)
{
	unsigned int r = 0;
	while (c--)
		r += a;
	return r;
}

static int leafval(int n, int a)
{
	int x, y;
	for (; n > 0; n--)
	{
		x = (int)times((unsigned int)a, 7);
		y = a + 3;
		a = x ^ y;
	}
	n = (int)times((unsigned int)a, 7) + a + 3;
	return n ? n : 1;
}

static int outer_ref(int k)
{
	return (k > 0 ? outer_ref(k - 1) : 0) + leafval(3, k) + 3 * k + k + 1000;
}

int main(void)
{
	int i, buf[8], dbl[8], s;
	unsigned int sum, ref;
	long l = -1021131558L, lr;
	unsigned long u = 0xC322C4DAUL, ur, ul;

	/* setjmp, longjmp out of frames that use the pool */
	ASSERT(outer(0) == outer_ref(0));
	ASSERT(depth == 1);
	ASSERT(outer(3) == outer_ref(3));
	ASSERT(depth == 5);

	/* lil, sil */
	for (i = 0; i < 8; i++)
		buf[i] = i * 5 - 9;
	s = walk(buf, dbl, 8);
	ASSERT(s == 136);
	for (i = 0; i < 8; i++)
		ASSERT(buf[i] == i * 5 - 8 && dbl[i] == 2 * (i * 5 - 9));

	/* a multiply by a byte constant */
	ASSERT(mul(7, 9) == ((21 + 9) ^ (1800 - 7) ^ 1785));
	ASSERT(mul(-300, 1234) == (int)((times(-300, 3) + 1234u) ^ (times(1234, 200) + 300u)
	    ^ times(-300, 255)));
	ASSERT(mul(0x7fff, -1) == (int)((times(0x7fff, 3) - 1u) ^ (times(-1, 200) - 0x7fffu)
	    ^ times(0x7fff, 255)));

	/* the code-memory readers */
	sum = ref = 0;
	for (i = 0; i < 8; i++)
	{
		sum = sum * 3 + CODE_READ8(wave, i);
		ref = times(ref, 3) + (i == 7 ? 255 : 1 << i);
	}
	ASSERT(sum == 6432 && ref == 6432);
	for (i = 0; i < 4; i++)
		sum += CODE_READ16(words, i) ^ (unsigned int)i;
	ASSERT(sum - 6432u - 1000u - 3u - 0xfedeu == 40003u);

	/* long shifts by a run-time count (bytes, then bits) against shifts
	 * by one */
	lr = l;
	ur = ul = u;
	for (i = 0; i < 32; i++)
	{
		cnt = i;
		ASSERT((l >> cnt) == lr && (u >> cnt) == ur && (u << cnt) == ul);
		lr >>= 1;
		ur >>= 1;
		ul <<= 1;
	}
	cnt = 13;
	ASSERT((l >> cnt) == -124650L && (u >> cnt) == 399638UL && (l << cnt) == 1486569472L);
	cnt = 24;
	ASSERT((l >> cnt) == -61L && (u >> cnt) == 195UL && (l << cnt) == -637534208L);
	cnt = 31;
	ASSERT((l >> cnt) == -1L && (u >> cnt) == 1UL && (l << cnt) == 0L);
	cnt = 8;
	ASSERT((u << cnt) == 0x22C4DA00UL && (l >> cnt) == -3988796L);

	/* a long against 0; minus a constant */
	lz = 0;
	ASSERT(lz == 0);
	lz = 0x10000L;
	ASSERT(lz != 0);
	lz -= 0x10001L;
	ASSERT(lz == -1L && lz != 0);
	lz -= -5L;
	ASSERT(lz == 4);
	lz = (long)cnt - 9;
	ASSERT(lz == -1L);

	/* division and remainder of bytes (DIV AB) and words, against
	 * repeated subtraction */
	for (i = 0; i < 700; i += 37)
	{
		unsigned int d, n, q = 0, r = (unsigned int)i;
		cnt = i % 251 + 1;
		d = (unsigned int)cnt;
		while (r >= d)
		{
			r -= d;
			q++;
		}
		n = (unsigned int)i;
		ASSERT(n / d == q && n % d == r);
		ASSERT(-i / cnt == -(int)q && -i % cnt == -(int)r);
	}
	finished();
	return 0;
}
