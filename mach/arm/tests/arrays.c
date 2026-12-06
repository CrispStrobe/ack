/* T-S1 arrays: static and automatic arrays, sum and reverse. */
#include <stdio.h>

int values[8] = { 3, 1, 4, 1, 5, 9, 2, 6 };

int main(void)
{
	int local[5];
	int i, sum = 0;

	for (i = 0; i < 8; i++)
		sum += values[i];
	printf("static sum=%d\n", sum);

	for (i = 0; i < 5; i++)
		local[i] = i * i;
	for (i = 4; i >= 0; i--)
		printf("local[%d]=%d\n", i, local[i]);
	printf("total=%d\n", sum + local[4]);
	return 0;
}
