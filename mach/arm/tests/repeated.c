/* The same constant again and again */
#include <stdio.h>

struct item { int a, b; long long c; int d; char e; } one, two;

int change(int *p) { *p += 3; return *p; }

int set_all(struct item *p, int x)
{
	int zero = 0, r;

	p->a = 0; p->c = 0; p->b = 0; p->d = 100000; p->e = 0;
	change(&zero);
	p->a += 0x12345; p->b = 100000;
	r = x / 7;			/* uses the scratch registers */
	p->d = 0; p->e = r;
	return zero + r;
}

int conditions(int x)
{
	int r = 0, s = 0;

	if (x > 3) { r = 5; s = 5; }
	else r = 1;
	if (x == 5) s = 0;
	one.a = 0;
	one.b = r;
	one.d = 0;
	return r * 100 + s * 10 + one.a + one.d;
}

int in_loop(int n)
{
	int i, t = 0;

	for (i = 0; i < n; i++) {
		two.a = 77; two.b = 77;
		t += change(&two.a);
		two.d = 77; two.a = 77;
		t += two.a + two.d % 10;
	}
	return t;
}

int main(void)
{
	int i;

	for (i = 0; i < 8; i++) {
		int r = set_all(&one, i * 9);

		printf("%d %d %d %d %d %d ", r, one.a, one.b, (int)one.c, one.d, one.e);
		printf("%d %d %d\n", conditions(i), in_loop(i), two.b);
	}
	return 0;
}
