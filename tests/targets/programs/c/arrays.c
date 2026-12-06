/* One-dimensional and two-dimensional arrays. */
#include <stdio.h>

static int row[8];
static int grid[3][4];

int main(void)
{
	int i, j, sum;

	for (i = 0; i < 8; ++i)
		row[i] = i * i;
	sum = 0;
	for (i = 0; i < 8; ++i)
		sum += row[i];
	printf("%d\n", sum);
	for (i = 0; i < 3; ++i)
		for (j = 0; j < 4; ++j)
			grid[i][j] = i * 10 + j;
	sum = 0;
	for (i = 0; i < 3; ++i)
		for (j = 0; j < 4; ++j)
			sum += grid[i][j];
	printf("%d %d %d\n", sum, grid[2][3], grid[0][1]);
	return 0;
}
