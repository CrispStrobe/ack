#include <stdio.h>

int main(void)
{
	char *s = "hello";
	int n = -12345;
	unsigned u = 0xdeadbeefU;
	long l = -123456789L;
	char c = 'Z';

	printf("str=[%s]\n", s);
	printf("dec=%d hex=%x oct=%o\n", n, n, n);
	printf("uns=%u hex=%lx\n", u, (unsigned long)u);
	printf("long=%ld\n", l);
	printf("char=%c\n", c);
	printf("width=[%8d] [%-8d] [%08d]\n", 42, 42, 42);
	printf("precision=[%.4d] [%.3s]\n", 7, s);
	return 0;
}
