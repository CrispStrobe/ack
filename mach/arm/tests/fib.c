/* T-S1 fib: iterative Fibonacci, ten values. */
#include <stdio.h>

int main(void)
{
	unsigned a = 0, b = 1, i, t;

	for (i = 0; i < 10; i++) {
		printf("fib(%u)=%u\n", i, a);
		t = a + b;
		a = b;
		b = t;
	}
	return 0;
}
