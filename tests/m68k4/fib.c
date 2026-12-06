#include <stdio.h>

static unsigned long fib(unsigned n)
{
	unsigned long a = 0, b = 1;

	while (n--) {
		unsigned long t = a + b;
		a = b;
		b = t;
	}
	return a;
}

int main(void)
{
	unsigned i;

	for (i = 0; i <= 20; i++)
		printf("fib(%u)=%lu\n", i, fib(i));
	return 0;
}
