/* Arrays: sum of i*i for i = 0..9 is 285. */
#include <stdio.h>

int vec[10];

int main(void)
{
	int i;
	int sum;

	sum = 0;
	for (i = 0; i < 10; i++)
		vec[i] = i * i;
	for (i = 0; i < 10; i++)
		sum += vec[i];
	printf("%d\n", sum);
	return 0;
}
