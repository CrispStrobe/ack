/* Register arguments of six bytes or more (mach/i51/README section 4): a
 * direct call that drops 6 argument bytes or more passes the first six in
 * R6:R7, R4:R5 and R2:R3 to .R6_<name>, and drops any further bytes after
 * the call; pointers keep the EM entry _<name>. Each procedure is reached
 * both ways, with each kind of entry: one that reads no argument, leaves
 * reading 6 bytes and fewer, a frame, an argument's address, varargs, a
 * long result, recursion, and the library (write, memcpy, memset). */
#include <stdarg.h>
#include <string.h>
#include <unistd.h>
#include "test.h"

/* reads no argument */
int count;
int none3(int a, int b, int c) { return ++count; }

/* a leaf: three words, a word and a long, two longs, four words */
int leaf3(int a, int b, int c) { return a - 2 * b + 3 * c; }
long leafwl(int a, long b) { return b - a; }
long leafll(long a, long b) { return a ^ (b << 1); }
int leaf4(int a, int b, int c, int d) { return a * b - c * d; }

/* reads two of its three arguments: the entry that ignores R2:R3 */
int firsttwo(int a, int b, int c) { return a * 100 + b; }

/* light: calls, its own arguments in registers */
int light3(int a, int b, int c)
{
	return leaf3(c, b, a) + leaf3(a, b, c);
}

/* a frame (an array): static or frame variant, whichever led keeps */
long framed3(int a, int b, int c)
{
	int v[4];
	int i;
	for (i = 0; i < 4; i++)
		v[i] = a + i * b - c;
	return (long)v[0] * v[3] + light3(v[1], v[2], c);
}

/* an argument's address taken: the arguments stay as the caller pushed */
static void bump(int* p) { *p += 5; }
int addrof3(int a, int b, int c)
{
	bump(&a);
	bump(&c);
	return a * 100 + b * 10 + c;
}

/* varargs */
long lsum(int n, ...)
{
	va_list ap;
	long s = 0;
	va_start(ap, n);
	while (n-- > 0)
		s += va_arg(ap, long);
	va_end(ap);
	return s;
}

/* recursion through the entries */
int tri(int n, int acc, int step) { return n ? tri(n - 1, acc + n * step, step) : acc; }

/* arguments computed from other calls, while earlier ones wait */
int leaf1x(int a) { return a + 1; }
int mix(int a, int b, int c) { return leaf3(leaf1x(a), leaf3(a, b, c), c); }

int (*volatile p3)(int, int, int) = leaf3;
int (*volatile pn)(int, int, int) = none3;
long (*volatile pwl)(int, long) = leafwl;
long (*volatile pll)(long, long) = leafll;
int (*volatile p4)(int, int, int, int) = leaf4;
int (*volatile pf2)(int, int, int) = firsttwo;
int (*volatile pl3)(int, int, int) = light3;
long (*volatile pfr)(int, int, int) = framed3;
int (*volatile pa)(int, int, int) = addrof3;
long (*volatile ps)(int, ...) = lsum;
int (*volatile pt)(int, int, int) = tri;
ssize_t (*volatile pw)(int, const void*, size_t) = write;

int main(void)
{
	volatile int x = 7, y = -3, z = 1000;
	char buf[8];

	ASSERT(none3(1, 2, 3) == 1 && pn(1, 2, 3) == 2);
	ASSERT(leaf3(x, y, z) == 3013 && p3(x, y, z) == 3013);
	ASSERT(leafwl(x, 0x10000L) == 0xfff9L && pwl(x, 0x10000L) == 0xfff9L);
	ASSERT(leafll(0x12345678L, 0x01010101L) == (0x12345678L ^ 0x02020202L)
	    && pll(0x12345678L, 0x01010101L) == (0x12345678L ^ 0x02020202L));
	ASSERT(leaf4(x, y, z, 2) == -2021 && p4(x, y, z, 2) == -2021);
	ASSERT(firsttwo(x, y, z) == 697 && pf2(x, y, z) == 697);
	ASSERT(light3(1, 2, 3) == 8 && pl3(1, 2, 3) == 8);
	ASSERT(framed3(5, 2, 1) == 4L * 10 + light3(6, 8, 1) && pfr(5, 2, 1) == 4L * 10 + light3(6, 8, 1));
	ASSERT(addrof3(1, 2, 3) == 628 && pa(1, 2, 3) == 628);
	ASSERT(lsum(2, 100000L, 23456L) == 123456L && lsum(1, -5L) == -5L
	    && ps(3, 1L, 2L, 0x10000L) == 0x10003L);
	ASSERT(tri(10, 0, 2) == 110 && pt(4, 1, 3) == 31);
	ASSERT(mix(x, y, z) == 1 * 8 - 2 * 3013 + 3 * 1000);
	ASSERT(write(1, "\n", 1) == 1 && pw(1, "\n", 1) == 1);
	memset(buf, 'q', sizeof buf);
	memcpy(buf + 2, "xyz", 3);
	ASSERT(buf[0] == 'q' && buf[2] == 'x' && buf[4] == 'z' && buf[5] == 'q');
	finished();
	return 0;
}
