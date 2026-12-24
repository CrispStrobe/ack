/* Functions that start with a large constant, and other constants after them */
#include <stdio.h>

int a = 5, b[3] = { 1, 2, 3 };

int f(int x) { return x + 100000; }
int g(int x) { return x - 100000; }
int h(int x) { return (x ^ 123456789) + a; }
int k(int x) { return x * 100003 + b[1]; }

int main(void)
{
	printf("%d %d %d %d %d %d\n", f(1), g(2), h(3), k(4), a, b[2]);
	printf("%d %d %d\n", f(-100000), a * 200000, k(a) - 700000);
	return 0;
}
