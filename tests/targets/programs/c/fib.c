/* The first 15 Fibonacci numbers, iteratively. */
#include <stdio.h>

int main(void)
{
	int a = 0, b = 1, i, t;

	for (i = 0; i < 15; ++i) {
		printf("%d\n", a);
		t = a + b;
		a = b;
		b = t;
	}
	return 0;
}
