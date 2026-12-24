/* Loops that go through the rows of a table: a part of each address does not
 * change in the inner loop. */
#include <stdio.h>

int a[5][8], b[8][5], c[5][5];
unsigned char bytes[6][16];
short halves[6][16];

int column(int j)
{
	int k, sum = 0;

	for (k = 0; k < 8; k++)
		sum = sum * 3 + b[k][j];
	return sum;
}

/* the column changes in the loop too */
int diagonal(int j)
{
	int k, sum = 0;

	for (k = 0; k < 5; k++) {
		sum = sum * 3 + c[k][j];
		j = (j + 1) % 5;
	}
	return sum;
}

/* the sum of the address is used twice */
int both(int j)
{
	int k, sum = 0;

	for (k = 0; k < 8; k++) {
		int *row = b[k];

		sum = sum * 3 + row[j] - row[0];
		row[j] = sum;
	}
	return sum;
}

void fill(int j, int n)
{
	int k;

	for (k = 0; k < 6; k++) {
		bytes[k][j] = n + k;
		halves[k][j] = n - k;
	}
}

int main(void)
{
	int i, j, k, sum;

	for (i = 0; i < 5; i++)
		for (j = 0; j < 8; j++) {
			a[i][j] = i * 7 + j;
			b[j][i] = i * 3 - j * j;
		}
	for (i = 0; i < 5; i++)
		for (j = 0; j < 5; j++) {
			sum = 0;
			for (k = 0; k < 8; k++)
				sum += a[i][k] * b[k][j];
			c[i][j] = sum;
		}
	for (i = 0; i < 5; i++)
		printf("%d %d %d %d %d\n", c[i][0], c[i][1], c[i][2], c[i][3], c[i][4]);
	for (j = 0; j < 5; j++)
		printf("%d %d %d\n", column(j), diagonal(j), both(j));
	for (j = 0; j < 16; j++)
		fill(j, j * 16);
	for (i = sum = 0; i < 6; i++)
		for (j = 0; j < 16; j++)
			sum = sum * 5 + bytes[i][j] - halves[i][j];
	printf("%d\n", sum);
	return 0;
}
