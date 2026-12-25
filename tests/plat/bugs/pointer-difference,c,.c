#include "test.h"

/* The difference of two pointers is an exact division by the size of an
 * element, which the C compiler does with a shift and a product. */

#define SIZES(X) X(1) X(2) X(3) X(4) X(5) X(6) X(7) X(8) X(12) X(14) X(20) \
	X(24) X(31) X(33) X(56) X(100) X(127) X(255)

#define DEFINE(n) struct s##n { char c[n]; }; \
	int minus##n(struct s##n *p, struct s##n *q) { return p - q; }
SIZES(DEFINE)

#define COUNT(n) (sizeof(memory) / n)
#define CHECK(n) { struct s##n *p = (struct s##n *) memory; int i; \
	for (i = 0; i <= COUNT(n); i++) { \
		if (minus##n(p + i, p) != i) fail(n); \
		if (minus##n(p, p + i) != -i) fail(n); \
		if (minus##n(p + i, p + 1) != i - 1) fail(n); \
	} }

long memory[130];
int numbers[10];

int main(void)
{
	int *p = numbers + 7;
	long *q = memory + 9;

	SIZES(CHECK)
	if (p - numbers != 7 || numbers - p != -7) fail(1000);
	if (&numbers[8] - &numbers[2] != 6) fail(1001);
	if (&numbers[1] - &numbers[9] != -8) fail(1002);
	if ((p - numbers) / 2 != 3 || (q - memory) % 4 != 1) fail(1003);
	if (q - memory > 9 || memory - q > -9) fail(1004);
	if ((int) sizeof(p - numbers) < (int) sizeof(int)) fail(1005);
	finished();
}
