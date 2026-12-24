/* Arguments that are on the stack while something above them is dropped */
#include <stdio.h>

unsigned char bytes[4] = { 225, 48, 26, 27 };
int three = 3, other = -102;

long long widen(int x) { return x * 100000LL; }
int narrow(int x) { return x + 1; }
int mixed(long long a, int b, int c) { return (int)(a / 1000) + b * 10 + c; }
int plain(int a, int b, int c) { return a * 100 + b * 10 + c; }
double *nothing(void) { return 0; }

int unused_value(int v)
{
	/* 0 & x leaves a value that nobody uses */
	return plain(65 - (0 & bytes[3]), v, !(v == other));
}

int wide_result(int v)
{
	return mixed(widen(v), v + 1, v + 2);
}

int nested(int v)
{
	return plain(mixed(widen(narrow(v)), narrow(v), 3), (int)widen(v), narrow(narrow(v)))
	    + mixed(widen(plain(v, 1, 2)), plain(1, v, 2), plain(1, 2, v));
}

int in_a_row(int v)
{
	int a = narrow(v), b = narrow(a);

	nothing();
	a += plain(a, b, narrow(b));
	nothing();
	return a + mixed(widen(b), nothing() == 0, narrow(v));
}

int main(void)
{
	int i;

	for (i = 0; i < 4; i++)
		printf("%d %d %d %d\n", unused_value(i), wide_result(i), nested(i), in_a_row(i));
	printf("%d\n", plain(65 - (0 & bytes[3]), three, !(three == other)));
	return 0;
}
