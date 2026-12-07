#include <stdio.h>

/* Iterative and recursive Fibonacci, to exercise calls, loops and the
 * stack. */

static int fib(int n)
{
	int a, b, i;

	if (n < 2)
		return n;
	a = 0;
	b = 1;
	for (i = 2; i <= n; i++)
	{
		int t;
		t = a + b;
		a = b;
		b = t;
	}
	return b;
}

static int rfib(int n)
{
	if (n < 2)
		return n;
	return rfib(n - 1) + rfib(n - 2);
}

int main(void)
{
	int i;

	for (i = 0; i <= 20; i++)
		printf("fib(%d)=%d\n", i, fib(i));
	printf("rfib(20)=%d\n", rfib(20));
	printf("fib(0)+fib(1)=%d\n", fib(0) + fib(1));
	return 0;
}
