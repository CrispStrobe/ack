#include <stdio.h>

static int vec[16];

int main(void)
{
	int i, sum;

	for (i = 0; i < 16; i++)
		vec[i] = i * i;
	sum = 0;
	for (i = 15; i >= 0; i--)
		sum += vec[i];
	printf("sum %d last %d\n", sum, vec[15]);
	return 0;
}
