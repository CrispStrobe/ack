/* The loop needs a constant and the address of the table. The constant went to
 * the register that had the address before the loop; the pass took it for the
 * address nevertheless. */
#include <stdio.h>

static int table[8] = { -75, 9, 75, -39, 87, 57, 82, 6 };
volatile int input = -42;

int product(int *p, int n)
{
	int i;
	volatile int x = n;
	signed char part[4];

	part[3] = 5;
	table[(*p | table[(*p << 3) & 7]) & 7] = !((input != -8) << 3);
	i = 3;
	while (i--) {
		part[3] *= (signed char)(x * 51);
		p = table + (i & 7);
	}
	return *p * 1000 + part[3];
}

int main(void)
{
	int i;

	printf("%d\n", product(&table[4], 7));
	printf("%d\n", product(&table[1], 1));
	input = -8;
	printf("%d\n", product(&table[2], 3));
	for (i = 0; i < 8; i++)
		printf("%d ", table[i]);
	printf("\n");
	return 0;
}
