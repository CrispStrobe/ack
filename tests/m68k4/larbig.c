#include <stdio.h>

struct pair {
	long a, b;
};

static struct pair arr[50000];

int main(int argc, char **argv)
{
	struct pair p;
	int i;

	(void)argv;
	i = 39999 + argc;	/* 40000 at runtime, not a compile-time constant */
	arr[i].a = 111;
	arr[i].b = 222;
	p = arr[i];
	printf("%ld %ld\n", p.a, p.b);
	i = 49999 + argc;
	arr[i] = p;
	printf("%ld %ld\n", arr[i].a, arr[i].b);
	return 0;
}
