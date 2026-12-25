/* Arguments of all sizes and numbers, also through pointers, with what
 * -fregister-arguments has to keep apart. */
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

struct three { char a, b, c; };
struct big { int v[5]; };

static int failures;

static void check(const char *what, long got, long want)
{
	if (got != want) {
		printf("%s: %ld, not %ld\n", what, got, want);
		failures++;
	}
}

int none(void) { return 7; }
int one(int a) { return a + 1; }
int four(int a, int b, int c, int d) { return a + 10 * b + 100 * c + 1000 * d; }
int five(int a, int b, int c, int d, int e) { return four(a, b, c, d) + 10000 * e; }
int six(int a, int b, int c, int d, int e, int f) { return five(a, b, c, d, e) - f; }
long mixed(int a, double b) { return a + (sizeof b == 8); }
long long wide(long long a, long long b) { return a - b; }
int narrow(signed char a, unsigned char b, short c, unsigned short d)
{
	return a + b + c + d;
}
int old(a, b) char a; short b; { a++; b--; return a * b; }
int tiny(struct three s) { return s.a + 2 * s.b + 3 * s.c; }
int large(struct big s, int n) { return s.v[0] + s.v[4] + n; }
int address(int a, int b) { int *p = &a; *p += b; return a; }
int changed(int a, int b) { while (b-- > 0) a += one(b) * none(); return a; }
int again(int a, int b, int c) { int r = four(a, b, c, 0); return r + four(c, b, a, 1) + a; }
int busy(int *a, int l, int r)
{
	int i = l, j = r, p = a[(l + r) / 2], t, n = 0;

	while (i <= j) {
		while (a[i] < p) i++;
		while (a[j] > p) j--;
		if (i <= j) { t = a[i]; a[i] = a[j]; a[j] = t; i++; j--; n++; }
	}
	if (l < j) n += busy(a, l, j);
	if (i < r) n += busy(a, i, r);
	return n;
}
int total(int n, ...)
{
	va_list ap;
	int s = 0;

	va_start(ap, n);
	while (n-- > 0)
		s += va_arg(ap, int);
	va_end(ap);
	return s;
}
int vtotal(const char *f, va_list ap) { return *f == 'i' ? va_arg(ap, int) : 0; }
int vone(const char *f, ...)
{
	int r;
	va_list ap;

	va_start(ap, f);
	r = vtotal(f, ap);
	va_end(ap);
	return r;
}
static int Increment(int x) { return x + none(); }
static int compare(const void *a, const void *b) { return *(const int *) a - *(const int *) b; }

struct three small = { 1, 2, 3 };
struct big more = { { 1, 2, 3, 4, 5 } };
int (*volatile pointer)(int, int, int, int, int) = five;
int (*volatile pointer4)(int, int, int, int) = four;
int (*volatile capital)(int) = Increment;

/* Calls at the end, with and without addresses in the own frame */
int through(int a, int b) { return four(b, a, 0, 0); }
int read(int *p, int *q) { int many[8]; memset(many, 1, sizeof many); return *p + 10 * *q; }
int locals(int a) { int x = a + 1, y = a + 2; return read(&x, &y); }
int parameter(int a, int b) { return read(&a, &b); }
int choice(int a, int b) { if (a) return one(b); if (b) return through(a, b); return 5; }
int loop(int n, int s) { return n == 0 ? s : loop(n - 1, s + n); }
int even(int n);
int odd(int n) { return n == 0 ? 0 : even(n - 1); }
int even(int n) { return n == 0 ? 1 : odd(n - 1); }
int ahead(int a) { return pointer4(a, 1, 2, 3); }

/* A structure on the stack right after a call with many arguments */
int after(void)
{
	five(1, 2, 3, 4, 5);
	return tiny(small);
}

int main(void)
{
	int a[] = { 5, 3, 9, 1, 7, 2, 8 }, i;

	check("one", one(none()), 8);
	check("four", four(1, 2, 3, 4), 4321);
	check("five", five(1, 2, 3, 4, 5), 54321);
	check("six", six(1, 2, 3, 4, 5, 6), 54315);
	check("nested", four(one(1), four(1, 0, 0, 0), one(four(2, 0, 0, 0)), 4), 4312);
	check("in an expression", 3 * one(4) + one(5) * four(1, 1, 0, 0), 81);
	check("mixed", mixed(3, 2.5), 4);
	check("wide", (long) wide(5000000000LL, 4999999990LL), 10);
	check("narrow", narrow(-3, 250, -1000, 65000), 64247);
	check("old", old(255, 5), 0);
	check("tiny", tiny(small), 14);
	check("large", large(more, 10), 16);
	check("address", address(4, 5), 9);
	check("changed", changed(1, 4), 71);
	check("again", again(1, 2, 3), 321 + 1123 + 1);
	check("total", total(6, 1, 2, 3, 4, 5, 6), 21);
	check("total of none", total(0), 0);
	check("vone", vone("i", 42), 42);
	check("pointer", pointer(1, 2, 3, 4, 5), 54321);
	check("pointer to four", pointer4(1, 2, 3, 4), 4321);
	check("capital", capital(3) + Increment(4), 21);
	check("after", after(), 14);
	check("through", through(3, 4), 34);
	check("locals", locals(1), 32);
	check("parameter", parameter(6, 7), 76);
	check("choice", choice(1, 8) + 100 * choice(0, 2) + 1000 * choice(0, 0), 5209);
	check("loop", loop(1000, 0), 500500);
	check("odd", odd(301) * 10 + even(301), 10);
	check("ahead", ahead(9), 3219);
	busy(a, 0, 6);
	for (i = 1; i < 7; i++)
		check("sorted", a[i - 1] <= a[i], 1);
	qsort(a, 7, sizeof *a, compare);
	check("qsort", a[0] * 10 + a[6], 19);
	check("strlen", (long) strlen("four"), 4);
	if (failures == 0)
		printf("ok\n");
	return failures != 0;
}
