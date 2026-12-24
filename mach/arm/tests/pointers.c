/* Calls through pointers */
#include <stdio.h>

typedef int (*function)(int, int);
struct table { function f[3]; long long (*wide)(int); void (*nothing)(void); };

int calls;
int add(int a, int b) { return a + b; }
int sub(int a, int b) { return a - b; }
int mul(int a, int b) { return a * b; }
long long wide(int a) { return a * 5000000000LL; }
void nothing(void) { calls++; }
struct table all = { { add, sub, mul }, wide, nothing };

int apply(function f, int a, int b) { return f(a, b); }
int twice(function f, function g, int x) { return f(g(x, 3), g(4, x)); }

int each(struct table *t, int x)
{
	int i, s = 0;

	for (i = 0; i < 3; i++) {
		s = s * 7 + t->f[i](x, i + 1);
		t->nothing();
	}
	return s + (int)(t->wide(x) >> 30);
}

function choose(int i) { return i ? sub : mul; }

int main(void)
{
	int i;

	for (i = 0; i < 4; i++)
		printf("%d %d %d %d\n", apply(all.f[i % 3], i, 9), twice(add, choose(i & 1), i),
		    each(&all, i), choose(i & 2)(i, 5));
	printf("%d\n", calls);
	return 0;
}
