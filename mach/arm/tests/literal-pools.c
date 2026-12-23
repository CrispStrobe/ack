/* A function with more constants than LDR can reach. The assembler has to
 * put a pool in the middle of it. The loop computes the same. */
#include <stdio.h>

#define ONE(n)    r = (r ^ (0x12345678 + 0x10101 * n)) + g; if (r & 64) g += 0x11000001 + n;
#define TEN(n)    ONE(n##0) ONE(n##1) ONE(n##2) ONE(n##3) ONE(n##4) \
                  ONE(n##5) ONE(n##6) ONE(n##7) ONE(n##8) ONE(n##9)
#define HUNDRED(n) TEN(n##0) TEN(n##1) TEN(n##2) TEN(n##3) TEN(n##4) \
                  TEN(n##5) TEN(n##6) TEN(n##7) TEN(n##8) TEN(n##9)

int g;

int large(int r)
{
	HUNDRED(1) HUNDRED(2) HUNDRED(3) HUNDRED(4)
	return r;
}

int loop(int r)
{
	int n;

	for (n = 100; n < 500; n++) {
		ONE(n)
	}
	return r;
}

int main(void)
{
	int i, a, b, bad = 0;

	for (i = 0; i < 50; i++) {
		g = i;
		a = large(i * 99991) + g;
		g = i;
		b = loop(i * 99991) + g;
		if (a != b)
			bad++;
	}
	printf("%d wrong\n", bad);
	return 0;
}
