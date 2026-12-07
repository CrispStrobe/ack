/*
 * Regression test for the 6500 code generator: subtraction with mixed
 * operands, and signed/unsigned comparisons.
 *
 * It guards two bugs that made printf("%d") print nothing:
 *   - "int constant minus a 2-byte local" (loc lol sbi) indexed the
 *     operand stack with the constant instead of the local's frame
 *     offset, so INT_MAX - 1 came out as 0x8fff;
 *   - "local minus a register pair" (lol sbi) subtracted the frame
 *     offset's high byte instead of the value's.
 *
 * Both made doprnt's "precision > INT_MAX - j - prefix" guard fire, so
 * every integer conversion bailed out before printing a digit.  The
 * expected output is in arith.expected next to this file.
 */
#include <limits.h>
#include <stdio.h>

static int sub_args(int a, int b)
{
	return a - b;
}

int main(void)
{
	int a = 300;
	int b = 100;
	int j = 1;
	int big = INT_MAX;

	/* constant minus local, the case that was broken */
	printf("%d\n", big - j);
	printf("%x\n", big - j);
	printf("%d\n", INT_MAX - 1);

	/* local minus local, and both mixed forms */
	printf("%d\n", a - b);
	printf("%d\n", 300 - b);
	printf("%d\n", a - 100);
	printf("%d\n", b - a);
	printf("%d\n", sub_args(a, b));

	/* a register-pair result as either operand */
	printf("%d\n", (a + b) - a);
	printf("%d\n", a - (b + a));

	/* comparisons: signed, unsigned, and at the word boundary */
	printf("%d\n", 0 > big - j);
	printf("%d\n", big - 2 > big - 3);
	printf("%d\n", (big - 1) == 32766);
	printf("%d\n", a < b);
	printf("%d\n", b < a);
	printf("%d\n", (0 - 1) < 0);
	printf("%d\n", (unsigned int)0xFFFF > (unsigned int)1);
	printf("%d\n", big > -1);

	/* the same overflow case for four-byte values (Cmi4) */
	printf("%d\n", 2147483647L > -1L);
	printf("%d\n", -200L < 0);
	printf("%ld\n", -200L);

	return 0;
}
