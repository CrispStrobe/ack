/* Register arguments of exported procedures (I51-PLAN M3.24, mach/i51/README
 * section 4): a direct call that drops 2 or 4 argument bytes passes them in
 * R6:R7 and R4:R5 to the register entry .R2_/.R4_<name>; pointers keep the EM
 * entry _<name>. Each procedure here is reached both ways, with each kind
 * of register entry be makes: a leaf and a light procedure (the body takes
 * the registers), static and frame variants (led keeps one), a procedure
 * that reaches its arguments' addresses (varargs, &arg), recursion, setjmp
 * and an assembly callee (strcmp). */
#include <setjmp.h>
#include <stdarg.h>
#include <string.h>
#include "test.h"

/* a leaf: one word, two words, one long */
int leaf1(int a) { return a * 3 + 1; }
int leaf2(int a, int b) { return a - 2 * b; }
long leafl(long a) { return a + 0x10001L; }
unsigned char leafc(unsigned char c, int k) { return (unsigned char)(c + k); }

/* light: calls, at most four word variables */
int light2(int a, int b)
{
	return leaf2(a, b) + leaf1(b);
}

/* a frame (an array): static or frame variant, whichever led keeps */
int framed(int a, int b)
{
	int v[4];
	int i;
	for (i = 0; i < 4; i++)
		v[i] = a + i * b;
	return v[0] + v[3] + light2(v[1], v[2]);
}

/* an argument's address taken: the arguments stay as the caller pushed */
static void bump(int* p) { *p += 5; }
int addrof(int a, int b)
{
	bump(&a);
	bump(&b);
	return a * 10 + b;
}

/* varargs: the register entry pushes them back */
int sum(int n, ...)
{
	va_list ap;
	int s = 0;
	va_start(ap, n);
	while (n-- > 0)
		s += va_arg(ap, int);
	va_end(ap);
	return s;
}

/* recursion, direct and mutual, through both entries */
int fib(int n) { return n < 2 ? n : fib(n - 1) + fib(n - 2); }
int down(int n, int acc);
int up(int n, int acc) { return n ? down(n - 1, acc + 2) : acc; }
int down(int n, int acc) { return n ? up(n - 1, acc * 2) : acc; }

/* setjmp across register-argument calls */
jmp_buf env;
int deep(int n, int code)
{
	int v[2];
	v[0] = n;
	v[1] = code;
	if (n == 0)
		longjmp(env, v[1]);
	return deep(n - 1, code) + v[0];
}

/* reached only through a pointer, and recursive through it: led keeps
 * the frame variant and drops the register entry nobody calls (and the
 * static variant that held .R4_ptronly) */
int (*volatile fp)(int, int);
int ptronly(int n, int k)
{
	int v[4];
	int i;
	for (i = 0; i < 4; i++)
		v[i] = n + i * k;
	v[2] = n ? fp(n - 1, k + 1) : k;
	return v[0] + v[2] + v[3] - v[1];
}

/* the same with one argument: no .R2_ adapter refers to .R4_ptronly1,
 * so led drops the frame variant's tail and forgets both register
 * entries, which were in the static variant it deleted (the Occam
 * runtime's b_close in CI) */
int (*volatile fp1)(int);
int ptronly1(int n)
{
	int v[4];
	int i;
	for (i = 0; i < 4; i++)
		v[i] = n + i;
	v[2] = n ? fp1(n - 1) : 1;
	return v[0] + v[2] + v[3] - v[1];
}

int (*volatile f1)(int) = leaf1;
int (*volatile f2)(int, int) = leaf2;
int (*volatile fl)(int, int) = light2;
int (*volatile ff)(int, int) = framed;
int (*volatile fa)(int, int) = addrof;
int (*volatile fs)(int, ...) = sum;
int (*volatile fr)(int) = fib;
long (*volatile fll)(long) = leafl;
int (*volatile fsc)(const char*, const char*) = strcmp;

int main(void)
{
	volatile int r;
	char s1[4], s2[4];

	ASSERT(leaf1(4) == 13 && f1(4) == 13);
	ASSERT(leaf2(10, 3) == 4 && f2(10, 3) == 4);
	ASSERT(leafl(0x12345L) == 0x22346L && fll(0x12345L) == 0x22346L);
	ASSERT(leafc(250, 10) == 4);
	ASSERT(light2(9, 2) == 12 && fl(9, 2) == 12);
	ASSERT(framed(1, 2) == 8 + light2(3, 5) && ff(1, 2) == 8 + light2(3, 5));
	ASSERT(addrof(1, 2) == 67 && fa(1, 2) == 67);
	ASSERT(sum(1, 7) == 7 && sum(3, 1, 2, 3) == 6 && fs(2, 4, 5) == 9);
	ASSERT(fib(10) == 55 && fr(10) == 55);
	fp = ptronly;
	ASSERT(fp(3, 1) == 30);
	fp1 = ptronly1;
	ASSERT(fp1(3) == 15);
	ASSERT(up(5, 1) == 18 && down(4, 3) == 18);
	r = setjmp(env);
	if (r == 0)
	{
		deep(4, 77);
		ASSERT(0);
	}
	ASSERT(r == 77);
	strcpy(s1, "abc");
	strcpy(s2, "abd");
	ASSERT(strcmp(s1, s2) < 0 && fsc(s2, s1) > 0 && strcmp(s1, s1) == 0);
	finished();
	return 0;
}
