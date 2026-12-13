/* Trace a diagonal in a 63-column raster. The compact host passes argc = 0. */
#include <stdio.h>

int main(int argc, char** argv)
{
	int row = 0, col = 0;
	unsigned sum = 0;
	do
	{
		sum += (row + argc) * 63 + col;
		if (++col == 63)
			col = 0;
		row++;
	} while (row < 256);
	printf("%u\n", sum);
	return 0;
}
