#include <stdio.h>
#include <stdlib.h>
#include <string.h>

/* sbrk() under stress: many small blocks, a big block, realloc growth and a
 * sorted table. */

#define N 200

static int cmp(const void* a, const void* b)
{
	return *(const int*)a - *(const int*)b;
}

int main(void)
{
	char* big;
	int* v;
	int i;
	long sum;

	v = malloc(N * sizeof(int));
	if (v == NULL)
	{
		printf("malloc failed\n");
		return 1;
	}
	for (i = 0; i < N; i++)
		v[i] = (i * 37) % 101;
	qsort(v, N, sizeof(int), cmp);
	printf("smallest=%d largest=%d middle=%d\n", v[0], v[N - 1], v[N / 2]);

	sum = 0;
	for (i = 0; i < N; i++)
		sum += v[i];
	printf("sum=%ld\n", sum);

	big = malloc(100000);
	if (big == NULL)
	{
		printf("big malloc failed\n");
		return 1;
	}
	memset(big, 'x', 100000);
	printf("big[0]=%c big[99999]=%c\n", big[0], big[99999]);
	free(big);

	v = realloc(v, 2 * N * sizeof(int));
	if (v == NULL)
	{
		printf("realloc failed\n");
		return 1;
	}
	v[2 * N - 1] = 4242;
	printf("realloc kept v[0]=%d v[%d]=%d\n", v[0], 2 * N - 1, v[2 * N - 1]);
	free(v);
	return 0;
}
