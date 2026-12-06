#include <stdio.h>

#define N 16

static int a[N];

int main(void)
{
	int i, sum = 0;

	for (i = 0; i < N; i++)
		a[i] = i * i - 7;
	for (i = N - 1; i >= 0; i--) {
		printf("%d ", a[i]);
		sum += a[i];
	}
	printf("\nsum=%d\n", sum);

	{
		int m[3][4];
		int j;
		for (i = 0; i < 3; i++)
			for (j = 0; j < 4; j++)
				m[i][j] = i * 10 + j;
		for (i = 0; i < 3; i++)
			printf("%d %d %d %d\n", m[i][0], m[i][1], m[i][2], m[i][3]);
	}
	return 0;
}
